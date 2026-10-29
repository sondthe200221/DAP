import json
import httpx
import numpy as np
import pytest
from vietlegal.bge import BgeEncoder


def encoder(monkeypatch, dimension=1024, digest='a'*64):
    requests=[]; real_client=httpx.Client
    def respond(request):
        if request.url.path=='/api/tags':
            return httpx.Response(200,json={'models':[{'name':'bge-m3:567m','digest':digest}]})
        body=json.loads(request.content); requests.append(body)
        return httpx.Response(200,json={'embeddings':[[2.0]+[0.0]*(dimension-1) for _ in body['input']]})
    monkeypatch.setattr(httpx,'Client',lambda **kw:real_client(**kw,transport=httpx.MockTransport(respond)))
    return BgeEncoder({'model_id':'BAAI/bge-m3','ollama_model':'bge-m3:567m','revision':'a'*64},num_gpu=0),requests


def test_bge_cpu_queries_use_pinned_model_and_normalized_1024_vectors(monkeypatch):
    model,requests=encoder(monkeypatch)
    vector=next(model.query_embed('Doanh nghiệp'))
    assert vector.shape==(1024,) and vector[0]==1 and np.linalg.norm(vector)==1
    assert requests[0]['options']['num_gpu']==0
    assert requests[0]['truncate'] is False
    assert requests[0]['input']==['Doanh nghiệp']


@pytest.mark.parametrize('dimension,digest',[(256,'a'*64),(1024,'b'*64)])
def test_bge_rejects_wrong_embedding_space(monkeypatch,dimension,digest):
    model,_=encoder(monkeypatch,dimension,digest)
    with pytest.raises(ValueError):list(model.query_embed('query'))


def test_bge_index_uses_1024_dimensions_and_metadata_filters(tmp_path,monkeypatch):
    from test_cpu_dense import fixture_index
    from vietlegal.bge import BgeDenseRetriever
    rows,cfg=fixture_index(tmp_path,monkeypatch)
    from pathlib import Path
    root=Path(cfg['index_path'])
    vectors=np.zeros((3,1024),dtype=np.float32)
    vectors[:,:256]=np.load(root/'vectors.npy')
    np.save(root/'vectors.npy',vectors)
    from vietlegal.cpu_dense import hash_file
    path=root/'index_manifest.json';m=json.loads(path.read_text());m['dimension']=1024
    m['files']['vectors.npy']=hash_file(root/'vectors.npy');path.write_text(json.dumps(m))
    monkeypatch.setattr(BgeDenseRetriever,'_artifact',lambda self,p:{'model_id':m['model_id'],'revision':m['revision']})
    from types import SimpleNamespace
    query=np.zeros(1024,dtype=np.float32);query[0]=1
    monkeypatch.setattr(BgeDenseRetriever,'_encoder',lambda self,p:SimpleNamespace(query_embed=lambda q:iter([query])))
    engine=BgeDenseRetriever(rows,cfg)
    hits=engine.search('question',5,{'topic_number':12})
    assert len(hits)==1 and hits[0]['id']=='a'
    assert hits[0]['retrieval_embedding']['dimension']==1024
    m['dimension']=256;path.write_text(json.dumps(m))
    with pytest.raises(ValueError,match='stale'):BgeDenseRetriever(rows,cfg)
    m['dimension']=1024;path.write_text(json.dumps(m))
    rows[0]['metadata']['retrieval_status']='superseded_extraction'
    with pytest.raises(ValueError,match='Blocked extraction'):BgeDenseRetriever(rows,cfg)


def test_bge_builder_resumes_from_last_completed_batch(tmp_path,monkeypatch):
    from scripts import build_bge_index as builder
    from tokenizers import Tokenizer,models,pre_tokenizers
    from pathlib import Path
    root=tmp_path; model=root/'model';model.mkdir()
    tok=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tok.pre_tokenizer=pre_tokenizers.Whitespace()
    tok.save(str(model/'tokenizer.json'));(model/'artifact_manifest.json').write_text('{}')
    rows=[{'id':'a','content':'First body','doc_type':'law'},
          {'id':'b','content':'Second body','doc_type':'law'},
          {'id':'blocked','content':'Unreviewed','doc_type':'precedent'}]
    artifact={'model_id':'BAAI/bge-m3','revision':'a'*64,'dimension':1024}
    monkeypatch.setattr(builder,'ROOT',root)
    monkeypatch.setattr(builder,'load_snapshot',lambda:(rows,{'retrieval':{'cpu_dense':{'model_path':str(model)}}},{}))
    monkeypatch.setattr(builder,'verified_bge',lambda p:artifact)
    calls=[]
    class FakeEncoder:
        fail=True
        def __init__(self,*args,**kwargs):pass
        def embed(self,batch,**kwargs):
            if self.fail and 'Second' in batch[0]:raise ConnectionError('interrupted')
            calls.extend(batch);v=np.zeros(1024,dtype=np.float32);v[0]=1
            return iter([v for _ in batch])
    monkeypatch.setattr(builder,'BgeEncoder',FakeEncoder)
    output=root/'data/index'
    with pytest.raises(ConnectionError):builder.build(output,1,0)
    state=json.loads((root/'data/index.building/checkpoint.json').read_text())
    assert state['completed']==1 and not output.exists()
    FakeEncoder.fail=False;builder.build(output,1,0)
    assert len(calls)==2 and 'First' in calls[0] and 'Second' in calls[1]
    manifest=json.loads((output/'index_manifest.json').read_text())
    assert manifest['passages']==2 and manifest['eligible_records']==2
    assert np.load(output/'vectors.npy').shape==(2,1024)
