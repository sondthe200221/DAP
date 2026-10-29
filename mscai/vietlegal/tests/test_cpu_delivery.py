import json
from pathlib import Path
import pytest
from types import SimpleNamespace
from vietlegal.cpu_dense import hash_file
from vietlegal.cpu_reranker import CpuCrossEncoder,MODEL_ID,REVISION,MODEL_FILE
from vietlegal.evaluation import file_hash


@pytest.mark.parametrize('changed', [{'model_id':'another/model'},{'revision':'b'*40},{'model_file':'wrong.onnx'},{}])
def test_reranker_rejects_unpinned_artifacts_before_model_loading(tmp_path,changed):
 manifest={'model_id':MODEL_ID,'revision':REVISION,'model_file':MODEL_FILE,'files':[]};manifest.update(changed)
 p=tmp_path/'artifact_manifest.json';p.write_text(json.dumps(manifest))
 config={'model_path':str(tmp_path),'artifact_sha256':hash_file(p) if changed else 'wrong-hash'}
 with pytest.raises(ValueError,match='Unpinned'):CpuCrossEncoder(config)


def test_backend_specific_reranker_error_preserves_fallback_order():
 r=CpuCrossEncoder.__new__(CpuCrossEncoder)
 def fail(*args,**kwargs):raise Exception('backend error')
 r.model=SimpleNamespace(rerank=fail)
 result=r.rerank('query',[{'id':'a'},{'id':'b'}],['a','b'])
 assert [x['id'] for x in result]==['a','b'] and all(x['rerank_status']=='fallback' for x in result)


def test_fresh_cpu_probes_are_locked_and_source_disjoint():
 root=Path(__file__).resolve().parents[1];p=root/'eval/enterprise_cpu_fresh22.v1.diagnostic.jsonl'
 fresh=[json.loads(l) for l in p.read_text(encoding='utf-8').splitlines()]
 assert len(fresh)==22 and file_hash(p)==p.with_suffix('.sha256').read_text().strip()
 old=[]
 for name in ('enterprise_68.v2.diagnostic.jsonl','enterprise_followup20.v1.diagnostic.jsonl'):
  old.extend(json.loads(l) for l in (root/'eval'/name).read_text(encoding='utf-8').splitlines())
 assert not {i for c in fresh for i in c['relevant_ids']} & {i for c in old for i in c['relevant_ids']}
 assert sum(bool(c['relevant_ids']) for c in fresh)==16
 assert all(c['reviewed'] is False for c in fresh)


def test_unaccented_fallback_does_not_call_cpu_dense_or_cross_encoder():
 from test_pipeline import ROWS,config
 from vietlegal.pipeline import Pipeline
 c=config();c['retrieval']['tokenizer']='vietnamese';engine=Pipeline(ROWS,c)
 def forbidden(*args,**kwargs):raise AssertionError('Unaccented request should bypass semantic model')
 engine.mode='cpu_hybrid';engine.cpu_dense=SimpleNamespace(search=forbidden)
 engine.cpu_reranker=SimpleNamespace(applies=lambda _:False)
 hits=engine.search('Muc phat hop dong thuong mai',5)
 assert hits and hits[0]['id']=='a'

def test_experiments_do_not_inherit_the_deployed_neural_profile(monkeypatch):
 from eval import cpu_experiments
 from test_pipeline import ROWS,config
 c=config();c['retrieval']['mode']='cpu_hybrid';c['retrieval']['cpu_reranker']={'enabled':True,'model_path':'missing'}
 monkeypatch.setattr(cpu_experiments,'load_snapshot',lambda:(ROWS,c,{}))
 baseline=cpu_experiments.baseline_engine()
 assert baseline.mode=='bm25' and baseline.cpu_dense is None and baseline.cpu_reranker is None
 assert c['retrieval']['mode']=='cpu_hybrid' and c['retrieval']['cpu_reranker']['enabled'] is True


def test_phobert_reranker_replaces_minilm_instead_of_loading_both(monkeypatch):
 from test_pipeline import ROWS,config
 import vietlegal.pipeline as module
 def forbidden(*args,**kwargs):raise AssertionError('Do not load two rerankers')
 monkeypatch.setattr(module,'CpuCrossEncoder',forbidden)
 monkeypatch.setattr(module,'LocalSequenceModel',lambda *args:SimpleNamespace(predict=lambda *args:{'score':1.0}))
 c=config();c['reranker']={'enabled':True,'model_path':'reviewed-checkpoint'}
 c['retrieval']['cpu_reranker']={'enabled':True,'model_path':'minilm'}
 p=module.Pipeline(ROWS,c)
 assert p.reranker is not None and p.cpu_reranker is None
 assert p.answer('Mức phạt hợp đồng thương mại?')['status']=='evidence_only'
