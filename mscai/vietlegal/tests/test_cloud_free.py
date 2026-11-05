"""Free-cloud transport/routing tests. No credentials, network or GPU required."""
from contextlib import contextmanager
import json
from pathlib import Path
from types import SimpleNamespace
import zipfile
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from vietlegal import space_rpc
from vietlegal.space_worker import SpaceWorker, source_request_allowed
from vietlegal.model_gateway import ModelGateway

KEY = 'test-key-with-at-least-thirty-two-characters'


def test_rpc_signature_replay_expiry_and_body_tampering():
    verifier = space_rpc.Verifier()
    wire, sig = space_rpc.pack('health', {}, key=KEY, now=1000)
    assert verifier.unpack(wire, sig, key=KEY, now=1001) == ('health', {})
    with pytest.raises(PermissionError, match='Replayed'):
        verifier.unpack(wire, sig, key=KEY, now=1001)
    with pytest.raises(PermissionError):
        verifier.unpack(wire.replace('health', 'generate'), sig, key=KEY, now=1001)
    with pytest.raises(ValueError, match='expired'):
        space_rpc.Verifier().unpack(wire, sig, key=KEY, now=1201)


def test_unsigned_generation_never_loads_engine_or_calls_gpu():
    def forbidden(*args):
        pytest.fail('Unauthenticated request reached an expensive operation')
    worker = SpaceWorker(forbidden, forbidden, key=KEY)
    wire, _ = space_rpc.pack('generate', {'messages': []}, key=KEY)
    assert worker.handle(wire, 'wrong')['code'] == 'invalid_request'


def test_rpc_budget_and_no_arbitrary_operations():
    with pytest.raises(ValueError):
        space_rpc.pack('shell', {}, key=KEY)
    with pytest.raises(ValueError, match='budget'):
        space_rpc.pack('generate', {'text': 'a'*space_rpc.MAX_REQUEST_BYTES}, key=KEY)


def test_free_quota_failure_does_not_retry_or_expose_remote_error(monkeypatch):
    monkeypatch.setenv('VIETLEGAL_SPACE_SECRET', KEY)
    calls = []
    class Job:
        def result(self, **kwargs):
            raise RuntimeError('secret DSN and private prompt: DO-NOT-LEAK')
        def cancel(self):
            calls.append('cancel')
    client = SimpleNamespace(submit=lambda *a, **k: (calls.append('submit') or Job()))
    with pytest.raises(space_rpc.CloudCapacityError) as error:
        space_rpc.call('health', {}, client=client)
    assert calls == ['submit', 'cancel']
    assert 'DO-NOT-LEAK' not in str(error.value)


@pytest.mark.parametrize('method,path', [
    ('POST', '/api/v2/auth/register'), ('GET', '/api/v1/legal/../../api/v2/auth/me'),
    ('GET', '/api/v1/legal/%2e%2e/auth/me'), ('GET', '/api/v1/legal/x?redirect=http://other'),
    ('POST', '/api/v1/legal/chat'), ('GET', 'https://other/api/v1/legal/status')])
def test_source_worker_cannot_proxy_auth_chat_or_external_urls(method, path):
    assert not source_request_allowed(method, path)


def test_remote_hybrid_branch_uses_existing_pipeline_and_preserves_trace():
    calls = []
    def answer(*args, **kwargs):
        calls.append((args, kwargs))
        return {'retrieval_trace': {'stages': [{'stage': s} for s in ('bm25', 'bge', 'rrf', 'minilm')]},
                'evidence': {'E1': {'id': 'source', 'content': 'Nội dung có nguồn'}}}
    worker = SpaceWorker(lambda: SimpleNamespace(answer=answer), lambda x: None, key=KEY)
    wire, sig = space_rpc.pack('retrieve', {'question': 'Co dong co quyen gi?', 'force_legal': True}, key=KEY)
    result = worker.handle(wire, sig)
    assert result['ok'] and result['result']['evidence']['E1']['id'] == 'source'
    assert calls[0][1] == {'retrieve_only': True, 'force_legal': True}
    assert [s['stage'] for s in result['result']['retrieval_trace']['stages']] == ['bm25', 'bge', 'rrf', 'minilm']


def test_worker_validates_generation_budget_before_gpu():
    def forbidden(*args):
        pytest.fail('Invalid request reached GPU')
    worker = SpaceWorker(forbidden, forbidden, key=KEY)
    wire, sig = space_rpc.pack('generate', {'messages': [{'role': 'user', 'content': 'hello'}],
        'max_tokens': 9999, 'num_ctx': 8192}, key=KEY)
    assert worker.handle(wire, sig)['code'] == 'invalid_request'


def test_hf_gateway_rejects_truncated_or_different_model(monkeypatch):
    monkeypatch.setattr(ModelGateway, 'fits', lambda *a, **k: True)
    good = {'model': 'Qwen/Qwen2.5-7B-Instruct', 'revision': 'a09a35458c702b33eeacc393d103063234e8bc28',
            'finish_reason': 'stop', 'content': '{"claims": []}'}
    monkeypatch.setattr(space_rpc, 'call', lambda *a, **k: good)
    gateway = ModelGateway({'generation': {'mode': 'hf_space', 'num_predict': 100}})
    assert gateway.chat([{'role': 'user', 'content': 'hello'}], schema={'type': 'object'}) == {'claims': []}
    good['finish_reason'] = 'length'
    with pytest.raises(ValueError, match='Incomplete'):
        gateway.chat([{'role': 'user', 'content': 'hello'}])
    good['finish_reason'] = 'stop'
    good['revision'] = 'other'
    with pytest.raises(ValueError, match='identity'):
        gateway.chat([{'role': 'user', 'content': 'hello'}])


def test_source_http_preserves_status_and_never_forwards_credentials():
    worker = SpaceWorker(lambda: None, lambda x: None, key=KEY)
    app = FastAPI()
    @app.get('/api/v1/legal/missing')
    def missing():
        from fastapi import HTTPException
        raise HTTPException(404, 'Không tìm thấy nguồn')
    worker.__dict__['source_app'] = app
    value = worker.dispatch('source_http', {'method': 'GET', 'path': '/api/v1/legal/missing'})
    assert value == {'status': 404, 'body': {'detail': 'Không tìm thấy nguồn'}}


def test_render_pipeline_does_not_load_corpus_or_local_model(monkeypatch):
    import vietlegal.cloud_api as cloud
    statements = []
    @contextmanager
    def db():
        def execute(sql, args):
            statements.append(sql)
            return SimpleNamespace(fetchone=lambda: {'config': {'data': {}}, 'manifest': {'records': 70428}})
        yield SimpleNamespace(execute=execute)
    monkeypatch.setattr(cloud, 'connect', db)
    monkeypatch.setenv('VIETLEGAL_CONFIG', str(Path(__file__).parents[1]/'config.cloud-free.yaml'))
    cloud.engine.cache_clear()
    try:
        pipeline = cloud.engine()
        assert not hasattr(pipeline, 'records')
        assert all('vl_records' not in sql for sql in statements)
        assert pipeline.config['generation']['mode'] == 'hf_space'
    finally:
        cloud.engine.cache_clear()


def test_render_health_does_not_call_gpu_or_corpus(monkeypatch):
    import vietlegal.cloud_api as cloud
    monkeypatch.setattr(cloud, 'call', lambda *a, **k: pytest.fail('health called HF'))
    client = TestClient(cloud.create_app())  # no lifespan: no DB needed for a liveness probe
    assert client.get('/healthz').json()['model_loaded_locally'] is False


def test_remote_embedding_keeps_dimension_and_normalization(monkeypatch):
    import vietlegal.cloud_api as cloud
    monkeypatch.setattr(cloud, 'call', lambda *a, **k: {'vector': np.ones(1024).tolist()})
    with pytest.raises(ValueError):
        next(cloud.RemoteEncoder().query_embed('thuế'))
    monkeypatch.setattr(cloud, 'call', lambda *a, **k: {'vector': (np.ones(1024)/32).tolist()})
    assert next(cloud.RemoteEncoder().query_embed('thuế')).shape == (1024,)


def test_bundle_contains_only_source_and_no_private_data(tmp_path):
    from scripts.build_free_cloud_bundle import build
    result = build(tmp_path/'space.zip')
    assert result['private_data_included'] is False
    with zipfile.ZipFile(tmp_path/'space.zip') as package:
        names = package.namelist()
        assert {'app.py', 'bootstrap.py', 'requirements.txt', 'config.cloud-free.yaml', 'SOURCE_MANIFEST.json'} <= set(names)
        assert not any(n.startswith(('data/', 'models/', '.git/')) or 'private-config' in n or '.env' in n for n in names)
    with pytest.raises(FileExistsError):
        build(tmp_path/'space.zip')


def test_embedding_endpoint_is_independent_of_generation_endpoint(monkeypatch):
    from vietlegal.bge import BgeEncoder
    monkeypatch.setenv('VIETLEGAL_MODEL_URL', 'https://not-an-embedding-service.invalid')
    monkeypatch.setenv('VIETLEGAL_EMBEDDING_URL', 'http://127.0.0.1:11434')
    assert BgeEncoder({}).base_url == 'http://127.0.0.1:11434'


def test_real_pipeline_accepts_hf_profile_only_with_reviewed_conversations():
    from vietlegal.pipeline import Pipeline
    c={'data':{}, 'retrieval':{'mode':'bm25'},'generation':{'mode':'hf_space'},
       'conversation':{'enabled':True}}
    pipeline=Pipeline([],c)
    assert pipeline.generator is None
    assert pipeline.answer('Quyền cổ đông?',retrieve_only=True)['evidence']=={}
    c['conversation']['enabled']=False
    with pytest.raises(ValueError,match='reviewed'):
        Pipeline([],c)


def test_compact_qdrant_filter_preserves_admissible_ids():
    from vietlegal.qdrant_bge import compact_record_filter
    records=[{'id':str(i)} for i in range(100)]
    for permitted in ([str(i) for i in range(99)], ['1','2','3']):
        f=compact_record_filter(records,permitted)
        for row in records:
            included=all(row['id'] in c.match.any for c in (f.must or []))
            excluded=any(row['id'] in c.match.any for c in (f.must_not or []))
            assert (included and not excluded)==(row['id'] in permitted)
    assert compact_record_filter(records,[r['id'] for r in records]) is None
    f=compact_record_filter(records,[str(i) for i in range(99)])
    assert len(f.must_not[0].match.any)==1


@pytest.mark.parametrize('values',[
    {'VIETLEGAL_DATABASE_URL':'postgresql://u:p@127.0.0.1/db?sslmode=require'},
    {'VIETLEGAL_DATABASE_URL':'postgresql://u:p@host.example:6543/db?sslmode=require'},
    {'VIETLEGAL_DATABASE_URL':'postgresql://u:p@host.example/db'},
    {'VIETLEGAL_QDRANT_URL':'http://insecure.example'},
    {'VIETLEGAL_HF_SPACE':'https://huggingface.co/spaces/name/space'},
    {'VIETLEGAL_HF_TOKEN':'account-password'},
    {'VIETLEGAL_PUBLIC_ORIGINS':'https://site.example/vietlegal'},
])
def test_cloud_setup_rejects_wrong_targets_and_credentials(values):
    from scripts.configure_cloud_free import validate
    with pytest.raises(ValueError):validate(values)


def test_hf_upload_rejects_unreviewed_files_and_zip_traversal(tmp_path):
    from scripts.deploy_hf_space import unpack_verified
    import hashlib
    for name in ('../private.txt','safe.py'):
        archive=tmp_path/(name.replace('/','_')+'.zip')
        with zipfile.ZipFile(archive,'w') as z:
            z.writestr(name,b'test')
            manifest={name:hashlib.sha256(b'test').hexdigest()}
            z.writestr('SOURCE_MANIFEST.json',json.dumps(manifest))
            if name=='safe.py':z.writestr('unreviewed-secret.env','hidden')
        with pytest.raises(ValueError):unpack_verified(archive,tmp_path/'target')


def test_upload_profile_indexes_all_filtered_fields_under_strict_mode(monkeypatch):
    import os,uuid,yaml
    if not os.environ.get('VIETLEGAL_TEST_DATABASE'):pytest.skip('Local database integration opt-in')
    from vietlegal.settings import load_environment
    from vietlegal.database import connect
    from vietlegal.qdrant_bge import client
    from vietlegal.ingestion_identity import ensure_profile
    from qdrant_client import models
    load_environment()
    root=Path(__file__).parents[1]
    config=yaml.safe_load((root/'config.upgrade.yaml').read_text(encoding='utf-8'))
    config['retrieval']['cpu_dense']['model_path']=str(root/'models/bge_m3')
    # Qdrant's Windows payload-index paths must stay below the OS path limit.
    q=client({});name='tu_'+uuid.uuid4().hex[:12]
    try:
        q.create_collection(name,vectors_config=models.VectorParams(size=1024,distance=models.Distance.COSINE,on_disk=True),
                            strict_mode_config=models.StrictModeConfig(enabled=True,unindexed_filtering_retrieve=False))
        fingerprint=ensure_profile(q,name,config)
        assert {'upload_id','index_fingerprint','embedding_revision'}<=set(q.get_collection(name).payload_schema)
        assert q.count(name,exact=True,count_filter=models.Filter(must=[models.FieldCondition(
            key='index_fingerprint',match=models.MatchValue(value=fingerprint))])).count==0
    finally:
        if q.collection_exists(name):q.delete_collection(name)
        q.close()
        with connect() as db:db.execute('DELETE FROM vl_index_profiles WHERE collection_name=%s',(name,))
