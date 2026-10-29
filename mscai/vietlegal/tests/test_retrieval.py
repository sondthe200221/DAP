import pytest
from vietlegal.retrieval import BM25Retriever, rrf, validate_dense_gate
from vietlegal.audit import audit_citations
from vietlegal.evaluation import metrics, validate_splits


ROWS = [
    {'id':'a', 'content':'doanh nghiệp thành lập công ty', 'article_title':'', 'doc_type':'law'},
    {'id':'b', 'content':'tranh chấp thương mại hợp đồng', 'article_title':'', 'doc_type':'judgment'},
    {'id':'c', 'content':'doanh nghiệp đăng ký công ty', 'article_title':'', 'doc_type':'law'},
]


def test_filter_before_topk_and_zero_match():
    engine = BM25Retriever(ROWS, tokenizer='regex')
    assert engine.search('thương mại', 1, {'doc_type':'law'}) == []
    assert engine.search('thương mại', 1)[0]['id'] == 'b'
    assert engine.search('zzzzzz', 5) == []


def test_article_title_outweighs_repeated_terms_in_long_body():
    rows = [
        {'id':'target','article_title':'Mức phạt vi phạm', 'content':'Giới hạn mức phạt.', 'doc_type':'law'},
        {'id':'noise','article_title':'Xử lý vi phạm hành chính',
         'content':'Mức phạt vi phạm hợp đồng thương mại. '*80, 'doc_type':'law'},
        {'id':'other','article_title':'Đăng ký doanh nghiệp', 'content':'Thủ tục đăng ký.', 'doc_type':'law'},
    ]
    assert BM25Retriever(rows).search('Mức phạt vi phạm hợp đồng thương mại',1)[0]['id']=='target'


def test_rrf_uses_rank_and_deduplicates_each_branch():
    ranked = rrf([[{'id':'a','score':100}, {'id':'a'}, {'id':'b'}], [{'id':'b'}, {'id':'a'}]])
    assert len(ranked) == 2
    assert ranked[0]['score'] == pytest.approx(1/61+1/62)


@pytest.mark.parametrize('answer', ['Kết luận [E99]', 'Kết luận không có nguồn', 'Kết luận [E0]', 'Kết luận [E01]'])
def test_citation_fail_closed(answer):
    assert not audit_citations(answer, {'E1'})['passed']


def test_valid_citation_not_semantic_proof():
    result = audit_citations('Nội dung [E1].', {'E1'})
    assert result['passed']
    assert result['semantic_verified'] is False


@pytest.mark.parametrize('draft,want',[
    ('Theo nguồn (E2).','Theo nguồn [E2].'),
    ('Theo nguồn (E1, E2, E5).','Theo nguồn [E1] [E2] [E5].'),
    ('Theo nguồn [E1, E2].','Theo nguồn [E1] [E2].'),
    ('Không có nguồn.','Không có nguồn.'),
])
def test_normalize_explicit_model_citation_formats(draft,want):
    from vietlegal.audit import normalize_citations
    assert normalize_citations(draft)==want


@pytest.mark.parametrize('draft',['Sai (E999).','Đúng [E1], sai (E999).','Sai (E01).','Sai (E0).','Thiếu nguồn.'])
def test_normalization_does_not_invent_or_validate_missing_sources(draft):
    from vietlegal.audit import normalize_citations
    assert not audit_citations(normalize_citations(draft),{'E1','E2'})['passed']


def test_dense_blocked_by_missing_provenance():
    with pytest.raises(ValueError):
        validate_dense_gate({'model_id':'m', 'dimension':4096}, {})


def test_metrics_and_split_leakage():
    assert metrics(['x','a','b'], {'a','b'}, 2) == {'recall':0.5, 'mrr':0.5}
    with pytest.raises(ValueError):
        validate_splits({'train':[{'question':' Công TY? '}], 'pilot':[{'question':'công ty?'}]})


def test_multiple_reranking_pairs_for_same_query_in_one_split_allowed():
    validate_splits({'train':[{'question':'q'}, {'question':'q'}], 'validation':[{'question':'other'}]})
