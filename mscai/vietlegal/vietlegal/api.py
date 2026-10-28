import asyncio
import json
import os
import re
from datetime import date
from threading import Lock
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
import yaml
from .pipeline import Pipeline, eligible_evidence
from .retrieval import read_records
from .official import read_official_laws
from .legal_registry import load_registry, annotate_records, registry_summary
from .law_identities import read_identities,annotate_identities
from .publications import publication_library

ROOT=Path(__file__).resolve().parents[1]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1,max_length=4000)
    session_id: str | None = None
    top_k: int = Field(default=5,ge=1,le=20)
    filters: dict[str,str|int|bool] = Field(default_factory=dict)
    as_of: date | None = None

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


def load_snapshot():
    path=Path(os.environ.get('VIETLEGAL_CONFIG',ROOT/'config.yaml')).resolve()
    config=yaml.safe_load(path.read_text(encoding='utf-8'))
    for group,fields in [('data',['records','manifest']),('classifier',['model_path']),('reranker',['model_path']),('nli',['model_path'])]:
        for field in fields:
            config[group][field]=str((path.parent/config[group][field]).resolve())
    for field in ['path','model_path','compatibility_report']:
        config['retrieval']['dense'][field]=str((path.parent/config['retrieval']['dense'][field]).resolve())
    for field in ('model_path','index_path'):
        if field in config['retrieval'].get('cpu_dense',{}):
            config['retrieval']['cpu_dense'][field]=str((path.parent/config['retrieval']['cpu_dense'][field]).resolve())
    if config['retrieval'].get('cpu_reranker',{}).get('model_path'):
        config['retrieval']['cpu_reranker']['model_path']=str((path.parent/config['retrieval']['cpu_reranker']['model_path']).resolve())
    manifest=json.loads(Path(config['data']['manifest']).read_text())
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
        registry=load_registry(path.parent/config['data']['legal_registry'],records)
        records=annotate_records(records,registry)
        config['data_quality']=registry_summary(records,registry)
    if config['data'].get('law_identities'):
        identities=read_identities(path.parent/config['data']['law_identities'])
        records=annotate_identities(records,identities)
        config.setdefault('data_quality',{}).update(identity_proofs=len(identities),
            title_identity_crosschecked_records=sum(bool(r.get('metadata',{}).get('law_identity')) for r in records))
    return records,config,manifest


def load_pipeline():
    records,config,manifest=load_snapshot()
    return Pipeline(records,config,manifest=manifest)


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
    load_lock=Lock()
    def engine():
        if app.state.pipeline is None:
            with load_lock:
                if app.state.pipeline is None: app.state.pipeline=load_pipeline()
        return app.state.pipeline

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
                'semantic_index':{'model_id':p.cpu_dense.manifest['model_id'],
                                  'revision':p.cpu_dense.manifest['revision'],
                                  'dimension':256,'passages':len(p.cpu_dense.passages)} if p.cpu_dense else None,
                'cpu_reranker':{'model_id':'cross-encoder/mmarco-mMiniLMv2-L12-H384-v1',
                                'candidate_k':p.cpu_reranker.candidate_k,
                                'accented_only':p.cpu_reranker.accented_only} if p.cpu_reranker else None,
                'generation_model':p.config['generation'].get('model') if p.generator else None,
                'nli_enabled':p.nli is not None,
                'data_quality':p.config.get('data_quality'),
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
        return {'publications':publication_library(engine().records),
                'note':'Danh mục các bản công bố chính thức đã nhập riêng. Nội dung điều được tra cứu; phụ lục/biểu mẫu (nếu có) xem trong tệp gốc. Chưa xác nhận đầy đủ hiệu lực hiện hành.'}

    @app.get('/api/v1/legal/records/{record_id}')
    def record_detail(record_id:str):
        record=next((r for r in engine().records if r['id']==record_id and eligible_evidence(r)),None)
        if record is None: raise HTTPException(status_code=404, detail='Không tìm thấy nguồn phù hợp.')
        return record

    @app.get('/api/v1/legal/config')
    def runtime_config():
        return {'chat_streaming':True,'token_streaming':False,'competition_enabled':False}

    @app.post('/api/v1/legal/chat')
    def chat(request:ChatRequest):
        kwargs={'as_of':request.as_of.isoformat()} if request.as_of else {}
        return compatible(engine().answer(request.message,request.top_k,request.filters,**kwargs),request)

    @app.post('/api/v1/legal/chat/stream')
    async def chat_stream(request:ChatRequest):
        p=engine()
        async def events():
            queue=asyncio.Queue(); loop=asyncio.get_running_loop()
            def progress(item): loop.call_soon_threadsafe(queue.put_nowait,item)
            kwargs={'as_of':request.as_of.isoformat()} if request.as_of else {}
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
    return app

app=create_app()
