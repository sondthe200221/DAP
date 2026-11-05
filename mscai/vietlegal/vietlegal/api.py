import asyncio
import json
import os
import re
from datetime import date
from typing import Literal
from threading import Lock
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
import yaml
from .pipeline import Pipeline, eligible_evidence
from .retrieval import read_records
from .official import read_official_laws
from .legal_registry import load_registry, annotate_records, registry_summary
from .law_identities import read_identities,annotate_identities
from .publications import publication_library
from .provision_history import annotate_histories
from .editions import read_editions,annotate_editions,mark_superseded_extractions
from .cpu_dense import hash_file
from .provision_rules import annotate_rules
from .supplements import load_supplements
from .pipeline import excerpt
from .documents import DocumentLibrary
from .document_changes import history as document_history,compare as compare_documents
from .provision_annotations import load_annotations
from .guidance import read_guidance
from .controlled_mix import read_mix_catalog
from .text_search import TextSearch

ROOT=Path(__file__).resolve().parents[1]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1,max_length=4000)
    session_id: str | None = None
    top_k: int = Field(default=5,ge=1,le=20)
    filters: dict[str,str|int|bool] = Field(default_factory=dict)
    as_of: date | None = None
    prefer_by_date: bool = Field(default=False,strict=True)

    @field_validator('as_of',mode='before')
    @classmethod
    def iso_date_only(cls,value):
        if value is not None and (not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value)):
            raise ValueError('Use an ISO calendar date YYYY-MM-DD')
        return value
    @field_validator('message')
    @classmethod
    def nonblank(cls,value):
        if not value.strip(): raise ValueError('Question is blank')
        return value.strip()

    @field_validator('filters')
    @classmethod
    def allowed_filters(cls,value):
        if set(value)-{'source','doc_type','law_id','topic_number','category','is_precedent'}:
            raise ValueError('Unsupported metadata filter')
        return value


class SupplementRequest(BaseModel):
    query: str = Field(min_length=2,max_length=4000)
    kinds: list[Literal['form','annex','editorial_note','attachment_index_entry']] = Field(default_factory=lambda:['form','annex'],min_length=1,max_length=4)
    law_id: str | None = Field(default=None,max_length=100)
    top_k: int = Field(default=5,ge=1,le=10)

    @field_validator('query')
    @classmethod
    def nonblank(cls,value):
        if not value.strip():raise ValueError('Blank supplement query')
        return value.strip()


class CompareSide(BaseModel):
    document_id: str = Field(min_length=1,max_length=100)
    record_id: str = Field(min_length=1,max_length=200)
    anchor_id: str | None = Field(default=None,max_length=60)


class CompareRequest(BaseModel):
    left: CompareSide
    right: CompareSide


def load_snapshot():
    path=Path(os.environ.get('VIETLEGAL_CONFIG',ROOT/'config.yaml')).resolve()
    from .settings import load_environment
    load_environment()
    config=yaml.safe_load(path.read_text(encoding='utf-8'))
    if config.get('data',{}).get('backend')=='postgres':
        from .database import load_release
        for group in ('cpu_dense','cpu_reranker'):
            if config['retrieval'].get(group,{}).get('model_path'):
                config['retrieval'][group]['model_path']=str((path.parent/config['retrieval'][group]['model_path']).resolve())
        if config.get('nli',{}).get('model_path'):
            config['nli']['model_path']=str((path.parent/config['nli']['model_path']).resolve())
        return load_release(config)
    for group,fields in [('data',['records','manifest']),('classifier',['model_path']),('reranker',['model_path']),('nli',['model_path'])]:
        for field in fields:
            config[group][field]=str((path.parent/config[group][field]).resolve())
    for field in ['path','model_path','compatibility_report']:
        if field in config['retrieval'].get('dense',{}):
            config['retrieval']['dense'][field]=str((path.parent/config['retrieval']['dense'][field]).resolve())
    for field in ('model_path','index_path'):
        if field in config['retrieval'].get('cpu_dense',{}):
            config['retrieval']['cpu_dense'][field]=str((path.parent/config['retrieval']['cpu_dense'][field]).resolve())
    if config['retrieval'].get('cpu_reranker',{}).get('model_path'):
        config['retrieval']['cpu_reranker']['model_path']=str((path.parent/config['retrieval']['cpu_reranker']['model_path']).resolve())
    manifest=json.loads(Path(config['data']['manifest']).read_text())
    if not manifest.get('records_sha256') or hash_file(config['data']['records'])!=manifest['records_sha256']:
        raise ValueError('Corpus bytes do not match the pinned manifest')
    records=read_records(config['data']['records'])
    known={r['id'] for r in records}
    for relative in config['data'].get('official_precedents',[]):
        row=json.loads((path.parent/relative).read_text(encoding='utf-8'))
        if row['id'] in known or row.get('doc_type')!='precedent':
            raise ValueError('Invalid or duplicate official precedent record')
        if (row.get('metadata',{}).get('precedent_verification')!='verified'
                or row['metadata'].get('content_scope')!='published_precedent_excerpt_only'):
            raise ValueError('Official precedent excerpt lacks verification metadata')
        records.append(row)
        known.add(row['id'])
    for relative in config['data'].get('official_laws',[]):
        for row in read_official_laws(path.parent/relative):
            if row['id'] in known: raise ValueError('Duplicate official law ID')
            records.append(row); known.add(row['id'])
    if config['data'].get('legal_registry'):
        config['data']['legal_registry']=str((path.parent/config['data']['legal_registry']).resolve())
        records=mark_superseded_extractions(records)
        registry=load_registry(config['data']['legal_registry'],records)
        records=annotate_records(records,registry)
        config['data_quality']=registry_summary(records,registry)
    if config['data'].get('law_identities'):
        identities=read_identities(path.parent/config['data']['law_identities'])
        records=annotate_identities(records,identities)
        config.setdefault('data_quality',{}).update(identity_proofs=len(identities),
            title_identity_crosschecked_records=sum(bool(r.get('metadata',{}).get('law_identity')) for r in records))
    records,note_stats=annotate_histories(records)
    config.setdefault('data_quality',{})['provision_source_notes']=note_stats
    if config['data'].get('edition_catalog'):
        for field in ('edition_catalog','publication_audit','supplement_records'):
            config['data'][field]=str((path.parent/config['data'][field]).resolve())
        editions=read_editions(config['data']['edition_catalog'],config['data']['publication_audit'],records)
        records=annotate_editions(records,editions)
        config['data_quality']['edition_publications_crosschecked']=len(editions['editions'])
        config['data_quality']['retired_extraction_records']=sum(r.get('metadata',{}).get('retrieval_status')=='superseded_extraction' for r in records)
    if config['data'].get('provision_rules'):
        config['data']['provision_rules']=str((path.parent/config['data']['provision_rules']).resolve())
        records=annotate_rules(records,config['data']['provision_rules'])
    if config['data'].get('provision_annotations'):
        config['data']['provision_annotations']=str((path.parent/config['data']['provision_annotations']).resolve())
    if config['data'].get('guidance_links'):
        config['data']['guidance_links']=str((path.parent/config['data']['guidance_links']).resolve())
    if config['data'].get('controlled_mix'):
        config['data']['controlled_mix']=str((path.parent/config['data']['controlled_mix']).resolve())
    return records,config,manifest


def load_pipeline(snapshot=None):
    records,config,manifest=snapshot or load_snapshot()
    p=Pipeline(records,config,manifest=manifest)
    p.supplements,p.supplement_publications,p.supplement_search=load_supplements(config,records)
    p.config.setdefault('data_quality',{}).update(corpus_hash_verified=True,
        supplement_record_count=len(p.supplements),supplement_publications=len(p.supplement_publications))
    return p


def compatible(result,request):
    articles=[{**r,'article_id':r['id']} for r in result['evidence'].values()]
    answer={**result,'selected_articles':articles,
            'relevant_docs':list(dict.fromkeys(f'{r["law_id"]}|{r["law_name"]}' for r in articles)),
            'relevant_articles':[f'{r["law_id"]}|{r["law_name"]}|{r["article"]}' for r in articles],
            'debug':{'status':result['status'],'audit':result['audit'],'timings_ms':result['timings_ms']}}
    return {'session_id':request.session_id,'message':request.message,'answer':answer,'tool_calls':[]}


def create_app(pipeline=None):
    app=FastAPI(title='VietLegal local RAG',version='0.1.0')
    # Lazy loading permits importing app without a corpus; startup health stays explicit.
    app.state.pipeline=pipeline
    app.state.document_library=None
    app.state.snapshot=None
    app.state.text_search=None
    load_lock=Lock()
    search_lock=Lock()
    def engine():
        if app.state.pipeline is None:
            with load_lock:
                if app.state.pipeline is None:
                    app.state.pipeline=load_pipeline(app.state.snapshot) if app.state.snapshot else load_pipeline()
        return app.state.pipeline

    def library():
        if app.state.document_library is None:
            with load_lock:
                if app.state.document_library is None:
                    if app.state.pipeline is not None:
                        records=app.state.pipeline.records;config=app.state.pipeline.config
                    else:
                        app.state.snapshot=load_snapshot();records,config,_=app.state.snapshot
                    annotations=None
                    if config.get('data',{}).get('provision_annotations'):
                        notes=read_official_laws(config['data']['supplement_records'])
                        annotations=load_annotations(config['data']['provision_annotations'],records,notes)
                    guidance=read_guidance(config['data']['guidance_links'],records) if config.get('data',{}).get('guidance_links') else None
                    mix=read_mix_catalog(config['data']['controlled_mix'],records) if config.get('data',{}).get('controlled_mix') else None
                    app.state.document_library=DocumentLibrary(records,annotations,guidance,mix)
        return app.state.document_library

    def text_index():
        lib=library()
        with search_lock:
            if app.state.text_search is None:
                if (engine().config.get('data',{}).get('backend')=='postgres'
                        and engine().config.get('retrieval',{}).get('text_search_backend')!='ephemeral_cache'):
                    from .postgres_search import PostgresTextSearch
                    app.state.text_search=PostgresTextSearch(lib,engine().config['data']['release_id'])
                else:
                    app.state.text_search=TextSearch(lib,ROOT/'data/runtime/text-search')
        return app.state.text_search

    @app.get('/api/v1/legal/search/options')
    def text_search_options():return text_index().options()

    @app.get('/api/v1/legal/search')
    def text_search(q:str=Query(default='',max_length=300),mode:Literal['phrase','all']='phrase',
                    source:str|None=Query(default=None,max_length=80),doc_type:Literal['law','judgment','precedent']|None=None,
                    area:str|None=Query(default=None,max_length=80),article:str|None=Query(default=None,max_length=100),
                    published_from:str|None=None,published_to:str|None=None,document_id:str|None=Query(default=None,max_length=100),
                    offset:int=Query(default=0,ge=0),limit:int=Query(default=10,ge=1,le=20),section_offset:int=Query(default=0,ge=0)):
        try:return text_index().search(q,mode,source,doc_type,area,published_from,published_to,article,document_id,offset,limit,section_offset)
        except ValueError as e:raise HTTPException(422,str(e))

    @app.get('/api/v1/legal/documents')
    def documents(q:str=Query(default='',max_length=300),source:str|None=Query(default=None,max_length=80),
                  doc_type:Literal['law','judgment','precedent']|None=None,
                  offset:int=Query(default=0,ge=0),limit:int=Query(default=20,ge=1,le=50)):
        return library().search(q,source,doc_type,offset,limit)

    @app.get('/api/v1/legal/mix/scopes')
    def mix_scopes():return library().mix.scopes()

    @app.get('/api/v1/legal/documents/{document_id}/mix')
    def mix(document_id:str,record_id:str=Query(min_length=1,max_length=200),as_of:str=Query(min_length=10,max_length=10),
            procedure:Literal['unknown','received_since_amendment','pending_before_regular','pending_before_dissolution_or_suspension']='unknown'):
        try:return library().mix.render(document_id,record_id,as_of,procedure)
        except KeyError:raise HTTPException(404,'Mục nguồn không thuộc văn bản đã chọn.')
        except ValueError as e:raise HTTPException(422,str(e))

    @app.get('/api/v1/legal/documents/by-record/{record_id}')
    def document_for_record(record_id:str):
        found=library().resolve(record_id)
        if found is None:raise HTTPException(404,'Không có nguồn đủ điều kiện đọc.')
        return found

    @app.get('/api/v1/legal/documents/{document_id}')
    def document(document_id:str):
        found=library().documents.get(document_id)
        if found is None:raise HTTPException(404,'Không tìm thấy nhóm văn bản.')
        return found

    @app.get('/api/v1/legal/documents/{document_id}/history')
    def history(document_id:str,record_id:str|None=Query(default=None,max_length=200)):
        try:return document_history(library(),document_id,record_id)
        except KeyError:raise HTTPException(404,'Không tìm thấy văn bản hoặc mục nguồn tương ứng.')

    @app.get('/api/v1/legal/documents/{document_id}/guidance')
    def guidance(document_id:str,record_id:str|None=Query(default=None,max_length=200)):
        try:return library().guidance.for_document(document_id,record_id)
        except KeyError:raise HTTPException(404,'Không tìm thấy văn bản hoặc mục nguồn tương ứng.')

    @app.post('/api/v1/legal/documents/compare')
    def compare(request:CompareRequest):
        try:return compare_documents(library(),request.left.model_dump(),request.right.model_dump())
        except KeyError:raise HTTPException(404,'Mục nguồn không thuộc văn bản đã chọn.')
        except ValueError as e:raise HTTPException(422,str(e))

    @app.get('/api/v1/legal/documents/{document_id}/sections/{record_id}')
    def document_section(document_id:str,record_id:str):
        found=library().section(document_id,record_id)
        if found is None:raise HTTPException(404,'Điều không thuộc nhóm văn bản đang đọc.')
        return found

    @app.get('/health')
    def health():
        p=engine()
        return {'status':'ok','record_count':len(p.records),'retrieval_mode':p.mode,
                'generation_mode':p.config['generation']['mode']}

    @app.get('/api/v1/legal/status')
    def runtime_status():
        p=engine()
        eligible=[r for r in p.records if eligible_evidence(r)]
        return {'status':'ok', 'record_count':len(p.records),
                'searchable_record_count':len(eligible),
                'sources':{source:sum(r.get('source')==source for r in eligible)
                           for source in sorted({r.get('source','unknown') for r in eligible})},
                'retrieval_mode':p.mode, 'generation_mode':p.config['generation']['mode'],
                'tokenizer':p.config['retrieval'].get('tokenizer','regex'),
                'semantic_index':{'storage':p.config['retrieval'].get('cpu_dense',{}).get('storage','numpy'),'model_id':p.cpu_dense.manifest['model_id'],
                                  'revision':p.cpu_dense.manifest['revision'],
                                  'dimension':p.cpu_dense.dimension,'passages':len(p.cpu_dense.passages)} if p.cpu_dense else None,
                'cpu_reranker':{'model_id':'cross-encoder/mmarco-mMiniLMv2-L12-H384-v1',
                                'candidate_k':p.cpu_reranker.candidate_k,
                                'accented_only':p.cpu_reranker.accented_only} if p.cpu_reranker else None,
                'generation_model':p.config['generation'].get('model') if p.generator else None,
                'nli_enabled':p.nli is not None,
                'nli':{'backend':p.config.get('nli',{}).get('backend','phobert'),
                       'model_id':getattr(p.nli,'manifest',{}).get('model_id','local_phobert'),
                       'revision':getattr(p.nli,'manifest',{}).get('revision'),
                       'policy':p.config.get('nli',{}).get('policy','advisory'),
                       'entailment_threshold':p.config.get('nli',{}).get('entailment_threshold',.8),
                       'legal_validity_certified':False} if p.nli else None,
                'data_quality':p.config.get('data_quality'),
                'supplement_record_count':len(getattr(p,'supplements',[])),
                'scope':['precedent']+[area['key'] for area in p.coverage if area['available']],
                'coverage':p.coverage}

    @app.get('/api/v1/legal/coverage')
    def coverage():
        return {'areas':engine().coverage,'note':'Phạm vi phản ánh nguồn trong corpus; không xác nhận mọi văn bản còn hiệu lực hoặc mọi lĩnh vực đều đầy đủ.'}

    @app.get('/api/v1/legal/data-quality')
    def data_quality():
        return engine().config.get('data_quality',{'completeness':'not_audited'})

    @app.get('/api/v1/legal/publications')
    def publications():
        p=engine();items=publication_library(p.records)
        reviewed={(s['number'],s['publication_date']):s for s in getattr(p,'supplement_publications',[])}
        for item in items:
            s=reviewed.get((item['number'],item['publication_date']))
            if s:item.update(supplement_counts=s['counts'],supplement_scope=s['docx_footnote_scope'],annexes_indexed=bool(s['counts']))
        return {'publications':items,'review_as_of':p.config.get('data_quality',{}).get('as_of','2026-10-28') if hasattr(p,'config') else '2026-10-28',
                'note':'Bản công bố, ngày và thành phần hợp nhất đã đối chiếu nguồn; phụ lục/biểu mẫu/chú thích được tra riêng, bản gốc giữ bố cục chính thức. Chưa chứng nhận đầy đủ hiệu lực.'}

    @app.post('/api/v1/legal/supplements/search')
    def supplement_search(request:SupplementRequest):
        p=engine();retriever=getattr(p,'supplement_search',None)
        filters={'content_kind':request.kinds}
        if request.law_id:filters['law_id']=request.law_id
        hits=retriever.search(request.query,request.top_k,filters) if retriever else []
        results=[]
        for row in hits:
            text,start,end=excerpt(row['content'],request.query,1600)
            results.append({k:row[k] for k in ('id','law_id','law_name','article_title','source_url','metadata')}|
                {'excerpt':text,'excerpt_start':start,'excerpt_end':end,'is_excerpt':start>0 or end<len(row['content'])})
        return {'results':results,'total_indexed':len(getattr(p,'supplements',[])),
                'note':'Trích đoạn phụ lục, biểu mẫu hoặc chú thích; không phải biểu mẫu điền tự động hoặc quy tắc pháp lý độc lập. Mở bản gốc để dùng bố cục đầy đủ.'}

    @app.get('/api/v1/legal/records/{record_id}')
    def record_detail(record_id:str):
        p=engine()
        record=next((r for r in p.records+getattr(p,'supplements',[]) if r['id']==record_id
            and (eligible_evidence(r) or r.get('metadata',{}).get('retrieval_status')=='superseded_extraction')),None)
        if record is None: raise HTTPException(status_code=404, detail='Không tìm thấy nguồn phù hợp.')
        return record

    @app.get('/api/v1/legal/config')
    def runtime_config():
        return {'chat_streaming':True,'token_streaming':False,'competition_enabled':False}

    @app.post('/api/v1/legal/chat')
    def chat(request:ChatRequest):
        if engine().config.get('conversation',{}).get('enabled'):
            raise HTTPException(409,'Mở /vietlegal để hỏi trong cuộc hội thoại có kiểm tra nguồn.')
        kwargs={'as_of':request.as_of.isoformat()} if request.as_of else {}
        if request.prefer_by_date:kwargs['prefer_by_date']=True
        return compatible(engine().answer(request.message,request.top_k,request.filters,**kwargs),request)

    @app.post('/api/v1/legal/chat/stream')
    async def chat_stream(request:ChatRequest):
        p=engine()
        if p.config.get('conversation',{}).get('enabled'):
            raise HTTPException(409,'Mở /vietlegal để hỏi trong cuộc hội thoại có kiểm tra nguồn.')
        async def events():
            queue=asyncio.Queue(); loop=asyncio.get_running_loop()
            def progress(item): loop.call_soon_threadsafe(queue.put_nowait,item)
            kwargs={'as_of':request.as_of.isoformat()} if request.as_of else {}
            if request.prefer_by_date:kwargs['prefer_by_date']=True
            task=asyncio.create_task(asyncio.to_thread(p.answer,request.message,request.top_k,request.filters,progress,**kwargs))
            def pack(event,data): return f'event: {event}\ndata: {json.dumps(data,ensure_ascii=False)}\n\n'
            try:
                while not task.done() or not queue.empty():
                    try: item=await asyncio.wait_for(queue.get(),timeout=0.2)
                    except asyncio.TimeoutError: continue
                    yield pack('status',item)
                result=await task
                yield pack('result',compatible(result,request))
                yield pack('done',{'stage':'response','status':'completed','message':'Hoàn tất'})
            except Exception:
                yield pack('error',{'stage':'response','status':'error','message':'Không xử lý được yêu cầu.'})
            finally:
                if not task.done(): task.cancel()
        return StreamingResponse(events(),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})
    from .conversation_api import router as conversation_router
    app.include_router(conversation_router(engine))
    return app

app=create_app()
