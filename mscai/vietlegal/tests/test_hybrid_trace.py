from types import SimpleNamespace
import pytest
from test_pipeline import ROWS,config
from vietlegal.pipeline import Pipeline


@pytest.mark.parametrize('question',['Mức phạt hợp đồng thương mại?', 'Muc phat hop dong thuong mai?'])
def test_hybrid_trace_records_both_branches_fusion_reranking_and_generation(question):
    c=config();c['retrieval']['tokenizer']='vietnamese'
    p=Pipeline(ROWS,c,generator=lambda q,e:'Theo căn cứ [E1].')
    p.mode='cpu_hybrid'
    calls=[]
    def dense(q,k,filters):
        calls.append('bge')
        return [{**ROWS[0],'score':.8}]
    p.cpu_dense=SimpleNamespace(search=dense,manifest={'model_id':'BAAI/bge-m3'})
    def rerank(q,rows,texts):
        calls.append('minilm')
        return [{**r,'rerank_status':'applied'} for r in rows]
    p.cpu_reranker=SimpleNamespace(applies=lambda q:True,candidate_k=15,rerank=rerank)
    value=p.answer(question)
    assert value['status']=='answered' and value['audit']['l1']['passed']
    assert calls==['bge','minilm']
    trace=value['retrieval_trace']
    assert [s['stage'] for s in trace['stages']]==['bm25','bge','rrf','minilm']
    assert all(s['elapsed_ms']>=0 and s['count']>0 for s in trace['stages'])
    assert trace['stages'][1]['ids']==['a']
    assert p.answer('Thời tiết ngày mai?')['retrieval_trace']['stages']==[]


def test_exact_lookup_trace_is_not_misrepresented_as_hybrid():
    p=Pipeline(ROWS,config())
    r=p.answer('Tra cứu Án lệ 44/2021/AL')
    assert [s['stage'] for s in r['retrieval_trace']['stages']]==['exact_reference']
