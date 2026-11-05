"""Request-scoped evidence -> local generation -> citation gate -> advisory NLI."""
import re
from contextvars import ContextVar
from time import perf_counter
from .audit import audit_citations, audit_claims, normalize_citations
from .retrieval import BM25Retriever, rrf, tokenize, matches
from .local_models import LocalSequenceModel, OllamaGenerator
from .domains import BY_KEY, detect_domain, domain_coverage, fold, clearly_nonlegal, insurance_subject
from .cpu_dense import CpuDenseRetriever
from .bge import BgeDenseRetriever
from .cpu_reranker import CpuCrossEncoder
from .cpu_nli import CpuNliAuditor
from .temporal import temporal_context,assess_temporal
from .source_selection import prefer_sources

_retrieval_trace=ContextVar('vietlegal_retrieval_trace',default=None)


def traced_retrieval(stage,action):
    trace=_retrieval_trace.get()
    if trace is None:return action()
    started=perf_counter()
    rows=action()
    entry={'stage':stage,'elapsed_ms':round((perf_counter()-started)*1000,2),
           'count':len(rows),'ids':[r['id'] for r in rows]}
    statuses=sorted({r['rerank_status'] for r in rows if r.get('rerank_status')})
    if statuses:entry['rerank_status']=statuses
    trace['stages'].append(entry)
    return rows


def eligible_evidence(row):
    return (row.get('metadata',{}).get('retrieval_status')!='superseded_extraction' and
            (row.get('doc_type') != 'precedent'
            or row.get('metadata', {}).get('precedent_verification') == 'verified'))


def is_labor_question(question):
    q=question.casefold()
    return not any(term in q for term in ['án lệ','an le','bản án','ban an','/al']) and any(term in q for term in
        ['lao động','lao dong','sa thải','sa thai','nhân viên','nhan vien',
         'tiền lương','tien luong','thử việc','thu viec','nghỉ việc','nghi viec',
         'nghỉ phép','nghi phep','thôi việc','thoi viec'])


def is_tax_question(question):
    q=question.casefold()
    if any(term in q for term in ['án lệ','an le','bản án','ban an','/al']):
        return False
    if re.search(r'\b(?:thuế|vat|gtgt|tndn|tncn)\b|hóa đơn|hoá đơn|hoa don|lệ phí|le phi|phi mon bai',q):
        return True
    if 'thuê' in q: return False
    # Bare unaccented "thue" is ambiguous. Require a tax operation or tax name.
    normalized=fold(q)
    return bool(re.search(r'\b(?:khai(?: sai| khong| man)?|nop|tron|no|khau tru|hoan|mien|giam|tinh|quyet toan) thue\b'
                         r'|\bthue (?:thu nhap|gia tri gia tang|xuat khau|nhap khau|tieu thu|mon bai)\b',normalized))


def rule_scope(question):
    q=question.casefold()
    # Intent and corpus coverage are separate: a missing dataset must not turn
    # a legal question into an out-of-scope question.
    if any(term in q for term in ['án lệ','an le','bản án','ban an','/al']):
        return 'precedent'
    if clearly_nonlegal(question): return 'out_of_scope'
    if is_tax_question(question):
        return 'tax'
    return detect_domain(question,exclude=('tax',))


def excerpt(content, question, budget):
    if len(content)<=budget: return content, 0, len(content)
    words=set(tokenize(question,'regex_fold'))
    # Select a contiguous original window. It is an excerpt, not a re-embedded chunk.
    starts=[0]+[m.end() for m in re.finditer(r'\n\s*\n|(?<=[.!?])\s+',content)]
    best=max(starts,key=lambda i: len(words & set(tokenize(content[i:i+budget],'regex_fold'))))
    end=min(len(content),best+budget)
    if end<len(content):
        boundary=content.rfind(' ',best,end)
        if boundary>best: end=boundary
    return content[best:end],best,end


class Pipeline:
    def __init__(self, records, config, generator=None, manifest=None):
        self.records=records; self.config=config
        self.has_labor=any(r.get('doc_type')=='law' and str(r.get('metadata',{}).get('topic_number'))=='20' for r in records)
        self.has_tax=any(r.get('doc_type')=='law' and str(r.get('metadata',{}).get('topic_number'))=='33' for r in records)
        self.coverage=domain_coverage(records)
        self.coverage_by_key={area['key']:area for area in self.coverage}
        self.topics={int(r['metadata']['topic_number']) for r in records
                     if r.get('doc_type')=='law' and str(r.get('metadata',{}).get('topic_number','')).isdigit()}
        self.bm25=BM25Retriever([r for r in records if eligible_evidence(r)],config['retrieval'].get('tokenizer','regex'))
        self.mode=config['retrieval'].get('mode','bm25')
        if self.mode not in {'bm25','cpu_dense','cpu_hybrid'}: raise ValueError('Invalid retrieval mode')
        self.dense=None  # Legacy Nemotron path removed; BGE is selected below.
        cpu_class=BgeDenseRetriever if config['retrieval'].get('cpu_dense',{}).get('backend')=='bge_m3' else CpuDenseRetriever
        if config['retrieval'].get('cpu_dense',{}).get('storage')=='qdrant':
            from .qdrant_bge import QdrantBgeRetriever
            cpu_class=QdrantBgeRetriever
        self.cpu_dense=cpu_class(records,config['retrieval']['cpu_dense']) if self.mode in {'cpu_dense','cpu_hybrid'} else None
        use_minilm=config['retrieval'].get('cpu_reranker',{}).get('enabled') and not config.get('reranker',{}).get('enabled')
        self.cpu_reranker=CpuCrossEncoder(config['retrieval']['cpu_reranker']) if use_minilm else None
        self.classifier=self._model('classifier'); self.reranker=self._model('reranker'); self.nli=self._model('nli')
        mode=config['generation'].get('mode','extractive')
        if mode not in {'extractive','ollama','hf_space'}: raise ValueError('Invalid generation mode')
        if mode=='hf_space' and not config.get('conversation',{}).get('enabled'):
            raise ValueError('HF generation requires the reviewed conversation flow')
        self.generator=generator or (OllamaGenerator(config['generation']) if mode=='ollama' else None)

    def _model(self, name):
        config=self.config.get(name,{})
        if name=='nli' and config.get('enabled') and config.get('backend')=='onnx_cpu':
            return CpuNliAuditor(config)
        return LocalSequenceModel(config['model_path'],name) if config.get('enabled') else None

    def search(self, question, top_k, filters=None):
        precedent_refs=set(re.findall(r'\b\d{1,3}/\d{4}/AL\b',question.upper()))
        if precedent_refs:
            # Structured identifiers must not dissolve into generic year/number tokens.
            exact=[r for r in self.records if r.get('doc_type')=='precedent'
                   and eligible_evidence(r) and r.get('article','').upper() in precedent_refs and matches(r,filters)]
            return traced_retrieval('exact_reference',lambda:[{**r,'score':1.0,'retrieval_source':'exact_reference'}
                    for r in sorted(exact,key=lambda r:r['id'])[:top_k]])
        k=self.config['retrieval'].get('candidate_k',15)
        k=max(k,top_k)
        if self.cpu_reranker and not self.cpu_reranker.applies(question):
            trace=_retrieval_trace.get()
            if trace is not None:trace['bypass_reason']='unaccented_bm25_policy'
            return traced_retrieval('bm25',lambda:self.bm25.search(question,top_k,filters))
        if self.cpu_reranker:k=max(k,self.cpu_reranker.candidate_k)
        sparse=traced_retrieval('bm25',lambda:self.bm25.search(question,k,filters)) if self.mode not in {'dense','cpu_dense'} else []
        dense=traced_retrieval('dense',lambda:self.dense.search(question,k,filters)) if self.dense else traced_retrieval(
            'bge' if self.cpu_dense.manifest.get('model_id')=='BAAI/bge-m3' else 'cpu_dense',
            lambda:self.cpu_dense.search(question,k,filters)) if self.cpu_dense else []
        dense=[r for r in dense if eligible_evidence(r)]
        results=traced_retrieval('rrf',lambda:rrf([sparse,dense],self.config['retrieval'].get('rrf_k',60),k)) if self.mode in {'hybrid','cpu_hybrid'} else (dense if self.mode in {'dense','cpu_dense'} else sparse)
        if self.cpu_reranker:
            candidates=results[:self.cpu_reranker.candidate_k]
            texts=[r.get('article_title','')+'\n'+excerpt(r['content'],question,1400)[0] for r in candidates]
            results=traced_retrieval('minilm',lambda:self.cpu_reranker.rerank(question,candidates,texts))
        if self.reranker:
            results=[{**r,'rerank_score':self.reranker.predict(question,excerpt(r['content'],question,1600)[0])['score']} for r in results]
            results.sort(key=lambda r:(-r['rerank_score'],r['id']))
        return results[:top_k]

    def answer(self, question, top_k=5, filters=None, progress=None, as_of=None, prefer_by_date=False, retrieve_only=False, force_legal=False):
        started=perf_counter(); timings={}; previous=started
        def stage(name):
            nonlocal previous
            now=perf_counter(); timings[name]=round((now-previous)*1000,2); previous=now
            if progress: progress({'stage':name,'status':'completed','message':name,'elapsed_ms':timings[name]})
        scope=rule_scope(question); classifier_status='rule_fallback'; confidence=None
        if force_legal and scope=='out_of_scope':scope='business'
        if self.classifier and scope in {'business','commerce','precedent','out_of_scope'}:
            try:
                prediction=self.classifier.predict(question); confidence=prediction['confidence']
                if confidence>=self.config['classifier'].get('confidence_threshold',0.6):
                    scope=prediction['label']; classifier_status='model'
            except (RuntimeError, ValueError, OSError):
                confidence=None
        stage('scope')
        trace={'mode':self.mode,'stages':[]}
        result={'question':question,'answer':'','status':'','scope':scope,'evidence':{},'retrieval_trace':trace,
                'audit':{},'timings_ms':timings,'classifier':{'mode':classifier_status,'confidence':confidence}}
        date_preference=self.config['retrieval'].get('source_policy')=='reviewed_date_preference' and prefer_by_date is True
        comparison_date=as_of or (self.config.get('data_quality',{}).get('as_of') if self.config['retrieval'].get('source_policy')=='reviewed_date_preference' else None)
        date_preference=date_preference and bool(comparison_date)
        if comparison_date:
            result['temporal_context']=temporal_context(comparison_date,self.config.get('data_quality',{}).get('as_of'))
            result['temporal_context']['date_origin']='selected' if as_of else 'review_snapshot'
            if date_preference:
                result['temporal_context']['note']='Ưu tiên nguồn theo các mốc đã có chứng cứ trong nhóm ứng viên liên quan; vẫn giữ nguồn chưa rõ ngày hoặc có chuyển tiếp để đối chiếu. Chưa kết luận pháp luật áp dụng cho hồ sơ.'
        coverage=self.coverage_by_key.get(scope)
        if coverage: result['coverage']=coverage
        missing_domain=coverage and not coverage['available'] and scope not in {'business','commerce'}
        if missing_domain:
            domain=coverage['label']
            result.update(status='no_evidence',answer=f'Câu hỏi thuộc lĩnh vực {domain}, nhưng bộ dữ liệu đang phục vụ chưa có đủ nguồn chuyên ngành này. Chưa đủ căn cứ để trả lời.')
            return result
        if scope=='out_of_scope':
            result.update(status='out_of_scope',answer='Câu hỏi chưa được nhận diện là vấn đề pháp lý liên quan đến doanh nghiệp. Vui lòng bổ sung tình huống hoặc thuật ngữ pháp lý cần tra cứu.')
            return result
        search_filters=filters
        domain=BY_KEY.get(scope)
        topic_numbers=tuple(topic for topic in domain.topics if topic in self.topics) if domain else ()
        insurance=insurance_subject(question) if scope=='social_insurance' else None
        if insurance and not (filters or {}).keys() & {'law_id','topic_number'}:
            subject,topic=insurance
            # The corpus assigns social insurance to subject 2 and employment/
            # unemployment insurance to 20. Do not infer the applicable law or
            # narrow mixed-insurance questions or explicit document selections.
            if topic not in topic_numbers:
                result.update(status='no_evidence',answer='Chưa có nhóm nguồn bảo hiểm phù hợp với nội dung câu hỏi. Vui lòng bổ sung nguồn trước khi áp dụng.')
                return result
            topic_numbers=(topic,)
            result['routing_policy']='insurance_primary_subject_'+subject
        if (scope=='customs' and 26 in topic_numbers and not (filters or {}).keys() & {'law_id','topic_number'}
                and re.search(r'\b(?:hai quan|thong quan)\b',fold(question))):
            # Explicit customs procedures should use the customs subject instead
            # of being displaced by generic tax rules. Cross-border trade without
            # these cues and explicitly chosen law/topic filters keep broader scope.
            topic_numbers=(26,)
            result['routing_policy']='customs_procedure_primary_subject'
        if topic_numbers:
            if filters and filters.get('doc_type')=='judgment':
                search_filters={**filters,'category':domain.categories}
            elif filters and filters.get('doc_type')=='precedent':
                search_filters=filters
            elif filters and 'topic_number' in filters and str(filters['topic_number']) not in {str(topic) for topic in topic_numbers}:
                result.update(status='no_evidence',answer='Bộ lọc đang loại trừ nhóm nguồn phù hợp với lĩnh vực của câu hỏi. Hãy bỏ hoặc đổi bộ lọc để tra cứu.')
                return result
            else:
                search_filters={**(filters or {}),'topic_number':filters['topic_number'] if filters and 'topic_number' in filters else topic_numbers}
        retrieval_query=question
        if scope=='tax' and re.search(r'\bkhai\s+(?:khống|khong|man)\b',question.casefold()):
            # Search both legal concepts for the colloquial expression; this
            # expands recall and does not decide which violation occurred.
            retrieval_query+=' Hành vi khai sai dẫn đến thiếu số tiền thuế phải nộp, hành vi trốn thuế'
            result['query_expansion']={'original':question,'retrieval_query':retrieval_query}
        token=_retrieval_trace.set(trace)
        try:
            hits=self.search(retrieval_query,max(top_k,16) if date_preference else top_k,search_filters)
        finally:
            _retrieval_trace.reset(token)
        if date_preference and comparison_date:
            explicit=bool((filters or {}).get('law_id')) or any(r.get('law_id') and fold(r['law_id']) in fold(question) for r in hits)
            hits=prefer_sources(hits,top_k,result['temporal_context'],explicit)
        stage('retrieval')
        evidence={}
        for i,row in enumerate(hits,1):
            text,start,end=excerpt(row['content'],question,self.config['generation'].get('max_evidence_chars',1600))
            if comparison_date and not date_preference:
                row={**row,'metadata':{**row.get('metadata',{}),'temporal_assessment':assess_temporal(row,result['temporal_context'])}}
            evidence[f'E{i}']={**row,'excerpt':text,'excerpt_start':start,'excerpt_end':end,'is_excerpt':start>0 or end<len(row['content'])}
        result['evidence']=evidence
        if retrieve_only:
            result['status']='sources_found' if evidence else 'no_evidence'
            return result
        if not evidence:
            result.update(status='no_evidence',answer='Không tìm thấy căn cứ phù hợp trong phạm vi lọc hiện tại. Vui lòng bổ sung số hiệu hoặc nội dung cần tra cứu.')
            return result
        if self.generator:
            try:
                answer=normalize_citations(self.generator(question,evidence))
                result['status']='answered'
            except (OSError, ValueError, KeyError, RuntimeError) as error:
                result.update(status='model_unavailable',answer='Mô hình sinh câu trả lời chưa sẵn sàng. Bạn có thể đọc các đoạn nguồn bên dưới.',error_type=type(error).__name__)
                return result
            except Exception as error:
                # HTTP transport errors must not expose prompts or credentials.
                result.update(status='model_unavailable',answer='Không gọi được mô hình local. Các nguồn tìm được vẫn hiển thị bên dưới.',error_type=type(error).__name__)
                return result
        else:
            answer='Các đoạn trích tìm được (chưa tổng hợp thành kết luận pháp lý):\n\n'+'\n\n'.join(f'[{eid}] {r["excerpt"]}' for eid,r in evidence.items())
            result['status']='evidence_only'
        stage('generation')
        l1=audit_citations(answer,set(evidence)); result['audit']['l1']=l1
        if not l1['passed']:
            result.update(status='citation_blocked',answer='Câu trả lời bị chặn vì thiếu hoặc có mã trích dẫn không hợp lệ. Vui lòng kiểm tra các nguồn bên dưới.')
        else:
            result['answer']=answer
            try:
                result['audit']['l2']=audit_claims(answer,evidence,self.nli,self.config.get('nli'))
            except Exception:
                result['audit']['l2']={'status':'unavailable','confidence':None,'claims':[],
                                     'decision':'block' if self.config.get('nli',{}).get('policy')=='enforce' else 'advisory',
                                     'warning':'NLI không khả dụng; chưa xác minh hỗ trợ ngữ nghĩa.'}
            if self.generator and result['audit']['l2'].get('decision')=='block':
                # One bounded rewrite, using the same request-scoped sources.
                # Every retry goes through both gates again; errors keep the draft hidden.
                nli_config=self.config.get('nli',{})
                retry=nli_config.get('repair_attempts',0)==1 and hasattr(self.generator,'repair') and result['audit']['l2']['status']=='warning'
                if retry:
                    initial_audit=result['audit']
                    result['audit']={**initial_audit,'repair':{'attempted':True,'accepted':False,
                        'initial_l1':initial_audit['l1'],'initial_l2':initial_audit['l2']}}
                    try:
                        revised=normalize_citations(self.generator.repair(question,evidence,initial_audit))
                        revised_l1=audit_citations(revised,set(evidence))
                        if revised_l1['passed']:
                            revised_l2=audit_claims(revised,evidence,self.nli,nli_config)
                            result['audit'].update(l1=revised_l1,l2=revised_l2)
                            if revised_l2.get('decision')=='pass':
                                result['answer']=revised
                                result['audit']['repair']['accepted']=True
                        else:
                            result['audit']['repair']['rejected_l1']=revised_l1
                    except Exception:
                        result['audit']['repair']['error']='repair_unavailable'
                if result['audit']['l2'].get('decision')=='pass':
                    stage('audit');timings['total']=round((perf_counter()-started)*1000,2)
                    return result
                unavailable=result['audit']['l2']['status'] in {'disabled','unavailable'}
                result.update(status='grounding_unavailable' if unavailable else 'grounding_blocked',
                    answer='Chưa hoàn tất kiểm tra nội dung câu trả lời với nguồn.' if unavailable else
                    'Chưa xác nhận được đầy đủ nội dung câu trả lời từ các đoạn nguồn. Vui lòng bổ sung tình tiết hoặc kiểm tra các nguồn bên dưới.')
        stage('audit'); timings['total']=round((perf_counter()-started)*1000,2)
        return result
