"""Request-scoped evidence -> local generation -> citation gate -> advisory NLI."""
import re
from time import perf_counter
from .audit import audit_citations, audit_claims
from .retrieval import BM25Retriever, DenseRetriever, rrf, tokenize, matches
from .local_models import LocalSequenceModel, OllamaGenerator


def eligible_evidence(row):
    return (row.get('doc_type') != 'precedent'
            or row.get('metadata', {}).get('precedent_verification') == 'verified')


def is_labor_question(question):
    q=question.casefold()
    return not any(term in q for term in ['án lệ','an le','bản án','ban an','/al']) and any(term in q for term in
        ['lao động','lao dong','sa thải','sa thai','nhân viên','nhan vien',
         'tiền lương','tien luong','thử việc','thu viec','nghỉ việc','nghi viec',
         'nghỉ phép','nghi phep','thôi việc','thoi viec'])


def rule_scope(question, labor_available=False):
    q=question.casefold()
    # Some older corpora lack topic 20. Avoid routing employment questions to
    # commercial law merely because they contain "contract" or "company".
    if is_labor_question(question):
        return 'labor' if labor_available else 'out_of_scope'
    for label, terms in [
        ('precedent',['án lệ','an le','bản án','ban an','/al']),
        ('business',['doanh nghiệp','doanh nghiep','công ty','cong ty','cổ đông','co dong','vốn điều lệ','von dieu le','hợp tác xã','hop tac xa','thành lập','thanh lap','giám đốc','giam doc','doanh nhân','tnhh','cổ phần','co phan']),
        ('commerce',['thương mại','thuong mai','hợp đồng','hop dong','phạt vi phạm','phat vi pham','đầu tư','dau tu','chứng khoán','chung khoan','mua bán','mua ban','hàng hóa','hang hoa','bồi thường','boi thuong','bất khả kháng','bat kha khang','giao hàng','chậm thanh toán'])]:
        if any(term in q for term in terms): return label
    return 'out_of_scope'


def excerpt(content, question, budget):
    if len(content)<=budget: return content, 0, len(content)
    words=set(tokenize(question))
    # Select a contiguous original window. It is an excerpt, not a re-embedded chunk.
    starts=[0]+[m.end() for m in re.finditer(r'\n\s*\n|(?<=[.!?])\s+',content)]
    best=max(starts,key=lambda i: len(words & set(tokenize(content[i:i+budget]))))
    end=min(len(content),best+budget)
    if end<len(content):
        boundary=content.rfind(' ',best,end)
        if boundary>best: end=boundary
    return content[best:end],best,end


class Pipeline:
    def __init__(self, records, config, generator=None, manifest=None):
        self.records=records; self.config=config
        self.has_labor=any(r.get('doc_type')=='law' and str(r.get('metadata',{}).get('topic_number'))=='20' for r in records)
        self.bm25=BM25Retriever([r for r in records if eligible_evidence(r)],config['retrieval'].get('tokenizer','regex'))
        self.mode=config['retrieval'].get('mode','bm25')
        if self.mode not in {'bm25','dense','hybrid'}: raise ValueError('Invalid retrieval mode')
        self.dense=DenseRetriever(records,config['retrieval']['dense'],manifest or {}) if self.mode!='bm25' else None
        self.classifier=self._model('classifier'); self.reranker=self._model('reranker'); self.nli=self._model('nli')
        mode=config['generation'].get('mode','extractive')
        if mode not in {'extractive','ollama'}: raise ValueError('Invalid generation mode')
        self.generator=generator or (OllamaGenerator(config['generation']) if mode=='ollama' else None)

    def _model(self, name):
        config=self.config.get(name,{})
        return LocalSequenceModel(config['model_path'],name) if config.get('enabled') else None

    def search(self, question, top_k, filters=None):
        precedent_refs=set(re.findall(r'\b\d{1,3}/\d{4}/AL\b',question.upper()))
        if precedent_refs:
            # Structured identifiers must not dissolve into generic year/number tokens.
            exact=[r for r in self.records if r.get('doc_type')=='precedent'
                   and eligible_evidence(r) and r.get('article','').upper() in precedent_refs and matches(r,filters)]
            return [{**r,'score':1.0,'retrieval_source':'exact_reference'}
                    for r in sorted(exact,key=lambda r:r['id'])[:top_k]]
        k=self.config['retrieval'].get('candidate_k',15)
        k=max(k,top_k)
        sparse=self.bm25.search(question,k,filters) if self.mode!='dense' else []
        dense=self.dense.search(question,k,filters) if self.dense else []
        dense=[r for r in dense if eligible_evidence(r)]
        results=rrf([sparse,dense],self.config['retrieval'].get('rrf_k',60),k) if self.mode=='hybrid' else (dense if self.mode=='dense' else sparse)
        if self.reranker:
            results=[{**r,'rerank_score':self.reranker.predict(question,excerpt(r['content'],question,1600)[0])['score']} for r in results]
            results.sort(key=lambda r:(-r['rerank_score'],r['id']))
        return results[:top_k]

    def answer(self, question, top_k=5, filters=None, progress=None):
        started=perf_counter(); timings={}; previous=started
        def stage(name):
            nonlocal previous
            now=perf_counter(); timings[name]=round((now-previous)*1000,2); previous=now
            if progress: progress({'stage':name,'status':'completed','message':name,'elapsed_ms':timings[name]})
        scope=rule_scope(question,self.has_labor); classifier_status='rule_fallback'; confidence=None
        if self.classifier and not is_labor_question(question):
            try:
                prediction=self.classifier.predict(question); confidence=prediction['confidence']
                if confidence>=self.config['classifier'].get('confidence_threshold',0.6):
                    scope=prediction['label']; classifier_status='model'
            except (RuntimeError, ValueError, OSError):
                confidence=None
        stage('scope')
        result={'question':question,'answer':'','status':'','scope':scope,'evidence':{},
                'audit':{},'timings_ms':timings,'classifier':{'mode':classifier_status,'confidence':confidence}}
        if scope=='out_of_scope':
            domains='doanh nghiệp, thương mại, lao động và án lệ' if self.has_labor else 'doanh nghiệp, thương mại và án lệ'
            result.update(status='out_of_scope',answer=f'Câu hỏi nằm ngoài phạm vi {domains} của hệ thống.')
            return result
        hits=self.search(question,top_k,filters); stage('retrieval')
        evidence={}
        for i,row in enumerate(hits,1):
            text,start,end=excerpt(row['content'],question,self.config['generation'].get('max_evidence_chars',1600))
            evidence[f'E{i}']={**row,'excerpt':text,'excerpt_start':start,'excerpt_end':end,'is_excerpt':start>0 or end<len(row['content'])}
        result['evidence']=evidence
        if not evidence:
            result.update(status='no_evidence',answer='Không tìm thấy căn cứ phù hợp trong phạm vi lọc hiện tại. Vui lòng bổ sung số hiệu hoặc nội dung cần tra cứu.')
            return result
        if self.generator:
            try:
                answer=self.generator(question,evidence)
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
                result['audit']['l2']=audit_claims(answer,evidence,self.nli)
            except (RuntimeError, ValueError, OSError):
                result['audit']['l2']={'status':'unavailable','confidence':None,'claims':[],
                                     'warning':'NLI không khả dụng; chưa xác minh hỗ trợ ngữ nghĩa.'}
        stage('audit'); timings['total']=round((perf_counter()-started)*1000,2)
        return result
