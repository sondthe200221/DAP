import numpy as np
from types import SimpleNamespace
from vietlegal.cpu_reranker import CpuCrossEncoder


def instance(scores):
 r=CpuCrossEncoder.__new__(CpuCrossEncoder);r.accented_only=True;r.candidate_k=16
 r.model=SimpleNamespace(rerank=lambda _q,_texts,batch_size:iter(scores))
 return r


def test_cpu_reranker_orders_without_modifying_original_sources():
 rows=[{'id':'a','content':'Nguồn a','retrieval_source':'bm25'},{'id':'b','content':'Nguồn b','retrieval_source':'bm25'}]
 ranked=instance([-.5,2.]).rerank('Câu hỏi',rows,['a','b'])
 assert [r['id'] for r in ranked]==['b','a']
 assert rows[0]=={'id':'a','content':'Nguồn a','retrieval_source':'bm25'}
 assert ranked[0]['rerank_status']=='applied' and ranked[0]['content']=='Nguồn b'


def test_cpu_reranker_rejects_nan_and_keeps_candidate_order_on_failure():
 rows=[{'id':'a'},{'id':'b'}]
 ranked=instance([np.nan,1.]).rerank('Câu hỏi',rows,['a','b'])
 assert [r['id'] for r in ranked]==['a','b'] and all(r['rerank_status']=='fallback' for r in ranked)


def test_cpu_reranker_bypasses_unaccented_questions():
 r=instance([])
 assert r.applies('Lương thử việc được tính ra sao?') is True
 assert r.applies('Luong thu viec duoc tinh ra sao?') is False
 assert r.rerank('question',[],[])==[]
