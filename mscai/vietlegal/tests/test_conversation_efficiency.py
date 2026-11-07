"""Offline regressions for inference savings, provenance and source review."""
from contextlib import contextmanager
from types import SimpleNamespace
import numpy as np
import pytest
from vietlegal.conversation import ConversationService, Draft, Review, render_reviewed_answer
from vietlegal.model_gateway import ModelGateway
from vietlegal.space_worker import SpaceWorker
from vietlegal import ingestion


def route():
    return dict(request_summary='Legal question', purpose='legal_or_case_question', ambiguity=None,
        questions=[], intent_status='clear', information_status='sufficient_general',resolved_request='General question')


def planner(replies):
    calls=[];values=iter(replies)
    def chat(*args, **kwargs):calls.append(args);return next(values)
    service=ConversationService(SimpleNamespace(config={}))
    service.gateway=SimpleNamespace(chat=chat, fits=lambda *a: True)
    return service,calls


def test_first_general_question_uses_one_planning_call():
    service,calls=planner([route()])
    result=service.plan([{'id':'u1','role':'user','content':'What rights do shareholders have?'}], {})
    assert result.action=='retrieve' and result.facts==[]
    assert result.query=='What rights do shareholders have?' and len(calls)==1


@pytest.mark.parametrize('case', ['case_facts','followup','attachment','saved_memory'])
def test_case_and_followup_memory_are_still_extracted(case):
    history=[{'id':'u1','role':'user','content':'I own six percent of Company Alpha.'}];memory={};r=route()
    if case=='case_facts':r['information_status']='sufficient_case'
    if case=='followup':history.append({'id':'u2','role':'user','content':'What records may I inspect?'})
    if case=='attachment':memory['attached_documents']=[{'id':'file1','state':'ready'}]
    if case=='saved_memory':memory['facts']=[{'source_message_ids':['u1']}]
    service,calls=planner([r, {'facts':[{'text':'inferred wording','source_message_ids':['u1'],
        'source_quote':history[0]['content']}], 'entities':[], 'current_topic':'Company rights'}])
    result=service.plan(history, memory)
    assert len(calls)==2 and result.facts[0].text==history[0]['content']
    assert result.facts[0].source_message_ids==['u1']


def upload_database(monkeypatch, rows):
    @contextmanager
    def connect():yield SimpleNamespace(execute=lambda *args: SimpleNamespace(fetchall=lambda: rows))
    monkeypatch.setattr(ingestion,'connect',connect)


def test_no_ready_uploads_never_embeds_or_connects_to_qdrant(monkeypatch):
    upload_database(monkeypatch,[])
    def forbidden(*a):pytest.fail('Empty upload search paid for embedding or Qdrant')
    monkeypatch.setattr(ingestion,'client',forbidden)
    assert ingestion.search_uploads({}, {'id':'user'}, 'conversation', forbidden)==[]


@pytest.mark.parametrize('compatible,lazy',[(False,True),(True,True),(True,False)])
def test_embedding_only_for_compatible_uploads_and_existing_vector_still_works(monkeypatch,compatible,lazy):
    upload_database(monkeypatch,[{'id':'up1','scope':'shared','metadata':{'index_fingerprint':'current' if compatible else 'obsolete'}}])
    events=[]
    q=SimpleNamespace(collection_exists=lambda *a: True,close=lambda: events.append('closed'),
        query_points_groups=lambda *a,**kw: (events.append(('search',kw['query'])) or SimpleNamespace(groups=[])))
    monkeypatch.setattr(ingestion,'client',lambda *a:q)
    monkeypatch.setattr(ingestion,'ensure_profile',lambda *a:'current')
    monkeypatch.setattr(ingestion,'verified_bge',lambda *a:{'revision':'revision'})
    vector=np.array([1.,0.],dtype=np.float32)
    def embed():events.append('embedded');return vector
    config={'retrieval':{'cpu_dense':{'model_path':'unused'}}}
    assert ingestion.search_uploads(config,{'id':'user'},'conversation',embed if lazy else vector)==[]
    assert events.count('embedded')==int(compatible and lazy)
    assert any(isinstance(x,tuple) and x[0]=='search' for x in events)==compatible
    assert events[-1]=='closed'


def test_conversation_defers_upload_vector_and_keeps_retrieval_trace(monkeypatch):
    from vietlegal import conversation
    def no_uploads(config,user,cid,vector,k):assert callable(vector);return []
    monkeypatch.setattr(conversation,'search_uploads',no_uploads)
    pipeline=SimpleNamespace(config={},answer=lambda *a,**k:{'evidence':{},'retrieval_trace':{'stages':[{'stage':'bge'}]}})
    service=ConversationService(pipeline)
    assert service.evidence({'id':'user'},'cid','question')=={}
    assert service.retrieval_trace['stages']==[{'stage':'bge'}]
    assert set(service.retrieval_trace['conversation_timings_ms'])=={'source_request','upload_search','context_selection'}


def test_blocked_review_explains_failure_without_publishing_rejected_claim():
    draft=Draft(claims=[{'id':1,'text':'Unsupported conclusion','source_ids':['E1']}],clarification='')
    review=Review(claims=[{'claim_id':1,'label':'needs_context','source_ids':['E1'],
        'supporting_passages':[],'reason':'Essential exception was not established.',
        'depends_on_claim_ids':[],'missing_context':'Essential exception was not established.'}],
        answer_complete=True,critical_missing=[])
    status,answer,accepted=render_reviewed_answer(draft,review)
    assert status=='needs_evidence' and accepted==set()
    assert 'Essential exception was not established.' in answer and 'Unsupported conclusion' not in answer


def test_worker_distinguishes_pipeline_load_from_search_without_gpu():
    loads=[]
    def load():
        loads.append(1)
        return SimpleNamespace(answer=lambda *a,**k:{'retrieval_trace':{'stages':[]},'evidence':{}})
    worker=SpaceWorker(load,lambda *a:pytest.fail('Retrieval invoked GPU'))
    a=worker.dispatch('retrieve',{'question':'Legal question'})
    b=worker.dispatch('retrieve',{'question':'Another question'})
    assert loads==[1]
    assert a['retrieval_trace']['worker_timings_ms']['cold_pipeline'] is True
    assert b['retrieval_trace']['worker_timings_ms']['cold_pipeline'] is False


def test_model_metrics_are_metadata_only_and_record_failures(monkeypatch):
    gateway=ModelGateway({'generation':{'mode':'hf_space','num_predict':100}})
    monkeypatch.setattr(gateway,'_chat',lambda *a:{'private':'PRIVATE_ANSWER'})
    assert gateway.chat([{'role':'user','content':'PRIVATE_PROMPT'}])=={'private':'PRIVATE_ANSWER'}
    def fail(*a):raise RuntimeError('PRIVATE_FAILURE')
    monkeypatch.setattr(gateway,'_chat',fail)
    with pytest.raises(RuntimeError):gateway.chat([],role='judge')
    assert [x['status'] for x in gateway.call_metrics]==['ok','failed']
    assert 'PRIVATE' not in str(gateway.call_metrics)
    assert all(set(x)=={'role','provider','max_output_tokens','status','elapsed_ms'} for x in gateway.call_metrics)
