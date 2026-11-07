"""Behavioral regression for private memory, source context and isolated persistence."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
import uuid
import pytest
from fastapi.testclient import TestClient
from vietlegal.evidence_context import select_context
from vietlegal.conversation import ConversationService,Plan,Review,Draft,render_reviewed_answer
from vietlegal.identity import password_hash,password_matches
from vietlegal.model_gateway import allowed_service_url
from vietlegal.ingestion import extract

def test_complete_clause_keeps_exception():
    text='1. Có quyền chuyển nhượng, trừ trường hợp bị hạn chế theo điều khoản liên quan.\n2. Nội dung khác.'
    result=select_context({'content':text,'semantic_passage':{'start':3}},'chuyển nhượng',max_tokens=40)
    assert 'trừ trường hợp' in result['excerpt']
    assert result['excerpt'].endswith('.')
    assert result['context_segments'][0]['start']==0

def test_oversized_clause_is_not_cut_mid_sentence():
    assert select_context({'content':'Nội dung '*1000},'nội dung',max_tokens=10)['excerpt']==''

def test_password_storage_is_salted_and_verifiable():
    a=password_hash('a-very-long-password');b=password_hash('a-very-long-password')
    assert a!=b and password_matches('a-very-long-password',a)
    assert not password_matches('wrong',a)
    with pytest.raises(ValueError):password_hash('short')

def test_remote_endpoint_needs_explicit_https_allowlist(monkeypatch):
    monkeypatch.setenv('VIETLEGAL_SERVICE_HOSTS','models.example.test')
    allowed_service_url('https://models.example.test')
    for url in ['http://models.example.test','https://other.example.test','https://user:pass@models.example.test']:
        with pytest.raises(ValueError):allowed_service_url(url)

def test_utf8_upload_extraction_and_size_guards():
    assert extract('case.txt','Hồ sơ tình huống liên quan đến hợp đồng và giao dịch.'.encode()).startswith('Hồ sơ')
    with pytest.raises(ValueError):extract('case.txt',b'x')

def test_content_identity_preserves_legal_changes_but_ignores_unicode_encoding():
    from vietlegal.ingestion_identity import content_hash
    import unicodedata
    text='1. Bồi thường 12 triệu đồng, trừ trường hợp miễn trách nhiệm.\n2. Nội dung khác.'
    assert content_hash(text)==content_hash(unicodedata.normalize('NFD',text.replace('\n','\r\n')))
    assert content_hash(text)!=content_hash(text.replace('12 triệu','13 triệu'))
    assert content_hash(text)!=content_hash(text.replace(', trừ trường hợp miễn trách nhiệm',''))

def planner_stub(route,memory=None):
    replies=iter([route,memory or {'facts':[],'entities':[],'current_topic':'Kiểm tra'}])
    p=ConversationService(SimpleNamespace(config={}))
    p.gateway=SimpleNamespace(chat=lambda *a,**k:next(replies),fits=lambda *a,**k:True)
    return p

def route_fixture(**updates):
    return {'request_summary':'Quyền cổ đông','purpose':'legal_or_case_question','ambiguity':None,'questions':[],
      'intent_status':'clear','information_status':'sufficient_general','resolved_request':'Quyền cổ đông?',**updates}

def test_planner_rejects_invented_memory_provenance():
    memory={'facts':[{'text':'Tình tiết giả','source_message_ids':['invented'],'source_quote':'trích dẫn giả'}],
            'entities':[],'current_topic':'cổ đông'}
    p=planner_stub(route_fixture(),memory)
    assert p.plan([{'id':'old','role':'user','content':'Tôi hỏi về một công ty.'},
                   {'id':'real','role':'user','content':'Cổ đông có quyền gì?'}],{}).facts==[]

def test_ambiguous_reference_forces_clarification():
    p=planner_stub(route_fixture(ambiguity={'mention':'Điều đó','candidates':['Điều 1','Điều 2']}))
    history=[{'id':'one','role':'user','content':'Tôi đọc Điều 1 và Điều 2.'},
             {'id':'two','role':'user','content':'Điều đó?'}]
    result=p.plan(history,{})
    assert result.action=='clarify' and 'Điều 1' in result.questions[0] and 'Điều 2' in result.questions[0]

def test_first_turn_is_not_rewritten_into_different_subject():
    p=planner_stub(route_fixture(resolved_request='Cộng đồng thông tin có quyền gì?'))
    result=p.plan([{'id':'real','role':'user','content':'Co dong pho thong co quyen gi?'}],{})
    assert result.action=='retrieve' and result.query=='Co dong pho thong co quyen gi?'

def test_missing_llm_rewrite_keeps_current_question_and_saved_topic():
    p=planner_stub(route_fixture(resolved_request=''))
    history=[{'id':'a','role':'user','content':'Cổ đông phổ thông có quyền gì?'},
             {'id':'b','role':'assistant','content':'Có các quyền theo nguồn được dẫn.'},
             {'id':'c','role':'user','content':'Quyền đó có bao gồm cổ tức không?'}]
    result=p.plan(history,{'query':'Quyền của cổ đông phổ thông'})
    assert result.action=='retrieve' and 'cổ tức' in result.query and 'cổ đông phổ thông' in result.query


def test_judge_cannot_invent_quote_or_omit_claims():
    p=ConversationService(SimpleNamespace(config={}))
    draft=Draft(claims=[{'id':1,'text':'Có quyền X','source_ids':['E1']}],clarification='')
    evidence={'E1':{'source':'law','excerpt':'Văn bản nói về điều kiện Y.'}}
    p.gateway=SimpleNamespace(chat=lambda *a,**k:{'claims':[{'claim_id':1,'label':'supported','source_ids':['E1'],'supporting_passages':['E99.P1'],'reason':'', 'depends_on_claim_ids':[], 'missing_context':''}],'answer_complete':True,'critical_missing':[]})
    assert p.judge(draft,evidence,'quyền X').claims[0].label=='unsupported'
    p.gateway=SimpleNamespace(chat=lambda *a,**k:{'claims':[],'answer_complete':True,'critical_missing':[]})
    with pytest.raises(ValueError,match='omitted'):p.judge(draft,evidence,'quyền X')
    with pytest.raises(ValueError,match='Duplicate'):
        Draft(claims=[{'id':1,'text':'Ý A','source_ids':['E1']},{'id':1,'text':'Ý B','source_ids':['E1']}],clarification='')

@pytest.mark.parametrize('complete,missing,status',[
    (True,[],'answered'),(False,[],'partial_answer'),(True,['Khía cạnh chưa được nguồn bao quát.'],'partial_answer')])
def test_unreviewed_draft_note_cannot_bypass_source_review(complete,missing,status):
    draft=Draft(claims=[{'id':1,'text':'Có quyền X trong điều kiện Y.','source_ids':['E1']}],
        clarification='Nhận định pháp lý bổ sung không được kiểm tra và không có nguồn.')
    review=Review(claims=[{'claim_id':1,'label':'supported','source_ids':['E1'],
        'supporting_passages':['E1.P1'],'reason':'','depends_on_claim_ids':[],'missing_context':''}],answer_complete=complete,
        critical_missing=missing)
    actual,answer,accepted=render_reviewed_answer(draft,review)
    assert actual==status and accepted=={1}
    assert draft.clarification not in answer
    if status!='needs_evidence':assert 'Có quyền X trong điều kiện Y. [E1]' in answer
    else:assert 'Có quyền X' not in answer

@pytest.fixture
def database():
    if not os.environ.get('VIETLEGAL_TEST_DATABASE'):pytest.skip('Set VIETLEGAL_TEST_DATABASE for isolated PostgreSQL integration')
    from vietlegal.settings import load_environment
    from vietlegal.database import initialize
    load_environment();initialize()

def test_private_upload_and_conversation_cannot_be_read_by_other_user(database,monkeypatch):
    from vietlegal.identity import create_user
    from vietlegal.database import connect
    from vietlegal.api import create_app
    from vietlegal.conversation import Plan
    suffix=uuid.uuid4().hex
    first=create_user('test-a-'+suffix,'long-password-a')
    second=create_user('test-b-'+suffix,'long-password-b')
    admin=create_user('test-admin-'+suffix,'long-password-admin',role='admin')
    app=create_app(SimpleNamespace(config={'retrieval':{'cpu_dense':{}}}))
    a=TestClient(app);b=TestClient(app);supervisor=TestClient(app)
    assert a.post('/api/v2/auth/login',json={'username':first['username'],'password':'long-password-a'},headers={'origin':'https://untrusted.example'}).status_code==403
    assert a.post('/api/v2/auth/login',json={'username':first['username'],'password':'long-password-a'}).status_code==200
    assert b.post('/api/v2/auth/login',json={'username':second['username'],'password':'long-password-b'}).status_code==200
    assert supervisor.post('/api/v2/auth/login',json={'username':admin['username'],'password':'long-password-admin'}).status_code==200
    conv=a.post('/api/v2/conversations',json={'title':'Kiểm tra quyền'}).json();cid=conv['id']
    assert b.get('/api/v2/conversations/'+cid).status_code==404
    text='Hợp đồng riêng giữa công ty A và cá nhân B. Không chia sẻ cho tài khoản khác.'
    up=a.post('/api/v2/uploads',data={'scope':'private','conversation_id':cid},files={'file':('private.txt',text.encode(),'text/plain')})
    assert up.status_code==200,up.text
    uid=up.json()['id']
    assert b.get('/api/v2/uploads/'+uid+'/text').status_code==404
    assert b.get('/api/v2/uploads/'+uid+'/file').status_code==404
    assert supervisor.get('/api/v2/uploads/'+uid+'/file').status_code==404
    assert b.post('/api/v2/uploads/'+uid+'/delete').status_code==404
    assert all(u['id']!=uid for u in b.get('/api/v2/uploads').json())
    assert b.post('/api/v2/uploads',data={'scope':'shared'},files={'file':('law.txt',text.encode(),'text/plain')}).status_code==403
    # A deterministic planning adapter tests persistence/identity independently of a live LLM.
    def plan(self,history,memory):
        return Plan(action='clarify',intent_status='clear',information_status='missing',query='',questions=['Bạn đang nói về công ty A hay công ty B?'],
                    missing=['Công ty'],facts=[],entities=[],reference_status='ambiguous',reference_candidates=['Công ty A','Công ty B'],current_topic='hợp đồng')
    monkeypatch.setattr(ConversationService,'plan',plan)
    turn={'message':'Công ty đó phải làm gì?','request_id':str(uuid.uuid4())}
    result=a.post('/api/v2/conversations/'+cid+'/messages',json=turn)
    assert result.status_code==200,result.text
    assert result.json()['status']=='clarification'
    assert a.post('/api/v2/conversations/'+cid+'/messages',json=turn).status_code==200
    assert a.post('/api/v2/conversations/'+cid+'/messages',json={**turn,'message':'Một câu hỏi khác'}).status_code==422
    saved=a.get('/api/v2/conversations/'+cid).json()
    assert len(saved['messages'])==2  # retry must not duplicate a durable turn
    assert b.post('/api/v2/conversations/'+cid+'/messages',json=turn).status_code==404
    with connect() as db:
        db.execute('DELETE FROM vl_uploads WHERE user_id IN (%s,%s)',(first['id'],second['id']))
        db.execute('DELETE FROM vl_conversations WHERE user_id IN (%s,%s)',(first['id'],second['id']))
        db.execute('DELETE FROM vl_sessions WHERE user_id IN (%s,%s)',(first['id'],second['id']))
        db.execute('DELETE FROM vl_users WHERE id IN (%s,%s)',(first['id'],second['id']))
        db.execute('DELETE FROM vl_sessions WHERE user_id=%s',(admin['id'],))
        db.execute('DELETE FROM vl_users WHERE id=%s',(admin['id'],))

def test_supabase_public_tables_do_not_expose_private_backend_data(database):
    from vietlegal.database import connect
    with connect() as db:
        rows=db.execute("""SELECT c.relname,c.relrowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname=current_schema() AND c.relkind='r' AND starts_with(c.relname,'vl_')""").fetchall()
    assert rows and all(r['relrowsecurity'] for r in rows)

def test_api_and_worker_can_initialize_schema_concurrently(database):
    from concurrent.futures import ThreadPoolExecutor
    from vietlegal.database import initialize
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(initialize) for _ in range(2)]
        for future in futures:future.result(timeout=30)

def test_concurrent_identical_upload_is_one_artifact(database):
    from concurrent.futures import ThreadPoolExecutor
    from vietlegal.identity import create_user
    from vietlegal.database import connect
    from vietlegal.ingestion import new_upload
    import secrets
    account=create_user('duplicate-test-'+uuid.uuid4().hex,secrets.token_urlsafe(24))
    cid=uuid.uuid4()
    with connect() as db:db.execute('INSERT INTO vl_conversations(id,user_id,title) VALUES (%s,%s,%s)',(cid,account['id'],'Duplicate acceptance'))
    payload='Tài liệu chỉ dùng kiểm thử nhập trùng đồng thời, không phải nguồn pháp luật.'.encode()
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(new_upload,account,cid,'same.txt',payload) for _ in range(2)]
            ids=[f.result(timeout=30) for f in futures]
        assert ids[0]==ids[1]
        with connect() as db:assert db.execute('SELECT count(*) AS n FROM vl_uploads WHERE user_id=%s',(account['id'],)).fetchone()['n']==1
    finally:
        with connect() as db:db.execute("UPDATE vl_uploads SET state='deleted' WHERE user_id=%s",(account['id'],))

def test_authentication_attempt_budget_is_shared_in_database(database):
    from hashlib import sha256
    from vietlegal.database import connect
    from vietlegal.api import create_app
    name='rate-test-'+uuid.uuid4().hex;key=sha256(('account:'+name).encode()).hexdigest()
    with connect() as db:db.execute('INSERT INTO vl_rate_limits(key,window_start,attempts) VALUES (%s,now(),20)',(key,))
    client=TestClient(create_app(SimpleNamespace(config={})))
    result=client.post('/api/v2/auth/login',json={'username':name,'password':'invalid-password'})
    assert result.status_code==429 and result.headers['retry-after']=='900'
    with connect() as db:db.execute('DELETE FROM vl_rate_limits WHERE key=%s',(key,))
