from hashlib import sha256
import json
from pathlib import Path
import re
from types import SimpleNamespace
import numpy as np
import pytest
from vietlegal.cpu_dense import CpuDenseRetriever,hash_file,snapshot_hash,passage_spans

class WordTokenizer:
 def encode(self,text,add_special_tokens=False):
  return SimpleNamespace(offsets=[m.span() for m in re.finditer(r'\S+',text)])


def test_token_passages_keep_source_offsets_and_overlap():
 content='Điều kiện hợp đồng có hiệu lực và trách nhiệm của các bên trong giao dịch.'
 spans=list(passage_spans(content,WordTokenizer(),max_tokens=6,overlap=2))
 assert spans[0][0]==0 and spans[-1][1]==len(content)
 assert all(0<=start<end<=len(content) for start,end in spans)
 assert all(right[0]<left[1] for left,right in zip(spans,spans[1:]))
 assert list(passage_spans('',WordTokenizer()))==[]
 with pytest.raises(ValueError):list(passage_spans(content,WordTokenizer(),4,4))


def test_snapshot_hash_detects_content_and_filter_changes():
 row={'id':'a','content':'Nội dung nguồn','metadata':{'topic_number':12},'doc_type':'law'}
 original=snapshot_hash([row])
 assert original!=snapshot_hash([{**row,'content':'Nội dung khác'}])
 assert original!=snapshot_hash([{**row,'metadata':{'topic_number':33}}])


def fixture_index(tmp_path,monkeypatch,blocked=False):
 import vietlegal.cpu_dense as module
 root=tmp_path/'index';root.mkdir();model=tmp_path/'model';model.mkdir()
 (model/'artifact_manifest.json').write_text('{}')
 rows=[{'id':'a','content':'Nguồn thứ nhất','doc_type':'law','metadata':{'topic_number':12}},
       {'id':'b','content':'Nguồn thứ hai','doc_type':'precedent' if blocked else 'law','metadata':{'topic_number':33}}]
 passages=[{'record_index':0,'record_id':'a','start':0,'end':5},
           {'record_index':0,'record_id':'a','start':6,'end':len(rows[0]['content'])},
           {'record_index':1,'record_id':'b','start':0,'end':len(rows[1]['content'])}]
 vectors=np.zeros((3,256),dtype=np.float32);vectors[:,0]=[.4,.8,1.]
 vectors[:,1]=np.sqrt(1-vectors[:,0]**2)
 np.save(root/'vectors.npy',vectors)
 (root/'passages.jsonl').write_text(''.join(json.dumps(p)+'\n' for p in passages))
 manifest={'snapshot_sha256':snapshot_hash(rows),'model_artifact_sha256':hash_file(model/'artifact_manifest.json'),
  'revision':'a'*40,'dimension':256,'model_id':'minishlab/potion-multilingual-128M','passages':3,'records':2,
  'files':{name:hash_file(root/name) for name in ('vectors.npy','passages.jsonl')}}
 (root/'index_manifest.json').write_text(json.dumps(manifest))
 monkeypatch.setattr(module,'verified_model',lambda _: {'revision':'a'*40,'model_id':'minishlab/potion-multilingual-128M'})
 query=np.zeros(256,dtype=np.float32);query[0]=1
 monkeypatch.setattr(module,'load_model',lambda _:SimpleNamespace(query_embed=lambda _question:iter([query])))
 return rows,{'index_path':str(root),'model_path':str(model)}


def test_cpu_dense_filters_before_topk_deduplicates_and_keeps_best_passage(tmp_path,monkeypatch):
 rows,config=fixture_index(tmp_path,monkeypatch)
 engine=CpuDenseRetriever(rows,config)
 assert [r['id'] for r in engine.search('query',5)]==['b','a']
 hit=engine.search('query',1,{'topic_number':12})[0]
 assert hit['id']=='a' and hit['semantic_passage']['start']==6
 assert engine.search('query',5,{'law_id':'missing'})==[]
 assert hit['content']==rows[0]['content']


def test_cpu_dense_rejects_changed_snapshot_and_unverified_precedents(tmp_path,monkeypatch):
 rows,config=fixture_index(tmp_path,monkeypatch,blocked=True)
 with pytest.raises(ValueError,match='Unverified precedent'):CpuDenseRetriever(rows,config)
 rows[0]['content']='Changed source'
 with pytest.raises(ValueError,match='stale'):CpuDenseRetriever(rows,config)


def test_cpu_dense_rejects_tampered_vectors(tmp_path,monkeypatch):
 rows,config=fixture_index(tmp_path,monkeypatch)
 path=Path(config['index_path'])/'vectors.npy';path.write_bytes(path.read_bytes()+b'changed')
 with pytest.raises(ValueError,match='hash mismatch'):CpuDenseRetriever(rows,config)
