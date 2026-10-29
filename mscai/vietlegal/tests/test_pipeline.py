import pytest
import json
from pathlib import Path
from fastapi.testclient import TestClient
from vietlegal.pipeline import Pipeline
from vietlegal.api import create_app

ROWS=[dict(id='a', law_id='L1', law_name='Luật thương mại', doc_type='law', article='Điều 301',
           article_title='Mức phạt vi phạm', content='Mức phạt hợp đồng thương mại không quá tám phần trăm giá trị phần nghĩa vụ hợp đồng bị vi phạm.',
           source_url='https://example.org', source='phapdien', metadata={}),
      dict(id='b', law_id='L2', law_name='Doanh nghiệp', doc_type='law', article='Điều 1',
           article_title='Đăng ký', content='Doanh nghiệp đăng ký công ty.',source='phapdien',metadata={}),
      dict(id='c', law_id='L3', law_name='Án lệ', doc_type='precedent',article='44/2021/AL',
           article_title='Án lệ 44/2021/AL',content='Tranh chấp hợp đồng.',source='anle',metadata={'precedent_verification':'verified'})]


def config():
    return {'retrieval':{'mode':'bm25','tokenizer':'regex','candidate_k':15},
            'generation':{'mode':'extractive','max_evidence_chars':2000},
            'classifier':{'enabled':False}, 'reranker':{'enabled':False}, 'nli':{'enabled':False}}


def test_unverified_precedent_never_used_as_evidence():
    unverified={**ROWS[2], 'metadata': {}}
    p=Pipeline([*ROWS[:2], unverified],config())
    assert p.answer('Tra cứu án lệ 44/2021/AL')['status']=='no_evidence'
    assert all(r['id'] != 'c' for r in p.search('Tranh chấp hợp đồng', 10))


@pytest.mark.parametrize('number,file_name', [('44/2021/AL','44-2021-AL.json'),
                                            ('67/2023/AL','67-2023-AL.json')])
def test_official_excerpt_wins_over_mislabeled_source_decision(number,file_name):
    official=json.loads((Path(__file__).parents[1]/'official'/file_name).read_text(encoding='utf-8'))
    wrong={**ROWS[2], 'metadata': {}, 'id':'wrong-'+file_name, 'article':number,
           'law_id':number, 'content':f'Án lệ {number} sai nhãn nguồn '*20}
    p=Pipeline([official, wrong],config())
    result=p.answer('Tra cứu Án lệ '+number)
    assert result['status']=='evidence_only'
    assert [r['id'] for r in result['evidence'].values()]==[official['id']]
    assert result['evidence']['E1']['metadata']['content_scope']=='published_precedent_excerpt_only'


def test_dense_results_cannot_bypass_precedent_review():
    class FakeDense:
        def search(self, *args):
            return [{**ROWS[2], 'metadata': {}, 'score': 1.0}]
    p=Pipeline(ROWS,config())
    p.dense=FakeDense()
    p.mode='dense'
    assert p.search('Tranh chấp hợp đồng', 5)==[]


def test_all_precedents_pending_is_a_valid_empty_search():
    p=Pipeline([{**ROWS[2], 'metadata': {}}],config())
    assert p.search('Tranh chấp hợp đồng', 5)==[]


def test_scope_fallback_and_extract_only():
    p=Pipeline(ROWS,config())
    assert p.answer('Thời tiết hôm nay?')['status']=='out_of_scope'
    result=p.answer('Mức phạt hợp đồng thương mại?')
    assert result['status']=='evidence_only'
    assert '[E1]' in result['answer']
    assert result['audit']['l1']['passed']
    assert result['audit']['l2']['status']=='disabled'


def test_no_evidence_with_metadata_filter():
    p=Pipeline(ROWS,config())
    assert p.answer('Doanh nghiệp',filters={'law_id':'does-not-exist'})['status']=='no_evidence'


def test_fake_citation_never_exposed():
    p=Pipeline(ROWS,config(),generator=lambda q,e:'Sai [E999]')
    result=p.answer('Mức phạt hợp đồng thương mại?')
    assert result['status']=='citation_blocked'
    assert '[E999]' not in result['answer']


def test_model_parenthesized_citation_is_displayed_after_validation():
    p=Pipeline(ROWS,config(),generator=lambda q,e:'Theo đoạn trích (E1).')
    result=p.answer('Mức phạt hợp đồng thương mại?')
    assert result['status']=='answered'
    assert result['answer']=='Theo đoạn trích [E1].'
    assert result['audit']['l1']['passed']


def test_unknown_parenthesized_model_citation_is_still_blocked():
    p=Pipeline(ROWS,config(),generator=lambda q,e:'Sai (E999).')
    result=p.answer('Mức phạt hợp đồng thương mại?')
    assert result['status']=='citation_blocked'
    assert 'E999' not in result['answer']


def test_model_error_fallback_is_honest():
    def broken(q,e): raise ConnectionError('unavailable')
    result=Pipeline(ROWS,config(),generator=broken).answer('Mức phạt hợp đồng thương mại?')
    assert result['status']=='model_unavailable'
    assert result['evidence']


def test_api_validation_and_sse():
    with TestClient(create_app(Pipeline(ROWS,config()))) as client:
        assert client.get('/health').json()['record_count']==3
        assert client.post('/api/v1/legal/chat',json={'message':'   '}).status_code==422
        assert client.post('/api/v1/legal/chat',json={'message':'Doanh nghiệp','top_k':999}).status_code==422
        res=client.post('/api/v1/legal/chat/stream',json={'message':'Mức phạt hợp đồng thương mại?'})
        assert res.status_code==200
        assert 'event: result' in res.text and 'event: done' in res.text
        assert 'event: token' not in res.text


def test_runtime_status_and_source_detail_exclude_unverified_precedent():
    unverified={**ROWS[2], 'metadata':{}}
    with TestClient(create_app(Pipeline([*ROWS[:2],unverified],config()))) as client:
        status=client.get('/api/v1/legal/status').json()
        assert status['record_count']==3 and status['searchable_record_count']==2
        assert status['generation_mode']=='extractive' and status['generation_model'] is None
        assert client.get('/api/v1/legal/records/a').json()['content']==ROWS[0]['content']
        assert client.get('/api/v1/legal/records/c').status_code==404
        assert client.get('/api/v1/legal/records/missing').status_code==404


@pytest.mark.parametrize('question', ['Công ty sa thải nhân viên được không?',
                                     'Bồi thường hợp đồng lao động thế nào?'])
def test_missing_labor_corpus_does_not_return_commercial_contract_evidence(question):
    answer=Pipeline(ROWS,config()).answer(question)
    assert answer['status']=='no_evidence' and answer['scope']=='labor' and not answer['evidence']


def test_labor_scope_is_enabled_only_when_topic_20_is_in_the_corpus():
    labor={**ROWS[0], 'id':'labor-125', 'article_title':'Áp dụng hình thức xử lý kỷ luật sa thải',
           'content':'Người lao động bị xử lý kỷ luật sa thải trong các trường hợp theo quy định.',
           'metadata':{'topic_number':20}}
    pipeline=Pipeline([*ROWS,labor],config())
    answer=pipeline.answer('Công ty sa thải người lao động khi nào?')
    assert answer['scope']=='labor' and answer['status']=='evidence_only'
    assert answer['evidence']['E1']['id']=='labor-125'
    with TestClient(create_app(pipeline)) as client:
        assert 'labor' in client.get('/api/v1/legal/status').json()['scope']


@pytest.mark.parametrize('question', ['Khai khống thuế bị phạt như thế nào?',
    'Công ty kê khai thuế sai bị xử lý ra sao?', 'Khai khong thue bi phat the nao?',
    'Hóa đơn giả bị xử phạt thế nào?', 'Doanh nghiệp bị phạt VAT ra sao?'])
def test_tax_questions_use_tax_sources_instead_of_commercial_penalties(question):
    tax={**ROWS[0], 'id':'tax-penalty', 'article_title':'Xử phạt hành vi khai sai thuế',
         'content':'Khai khống thuế, khai sai thuế và sử dụng hóa đơn giả bị xử phạt theo pháp luật thuế.',
         'metadata':{'topic_number':33}}
    pipeline=Pipeline([*ROWS,tax],config())
    answer=pipeline.answer(question)
    assert answer['scope']=='tax' and answer['status']=='evidence_only'
    assert {r['id'] for r in answer['evidence'].values()}=={'tax-penalty'}


def test_tax_without_tax_corpus_reports_missing_evidence_and_respects_filters():
    pipeline=Pipeline(ROWS,config())
    result=pipeline.answer('Khai khống thuế bị phạt như thế nào?')
    assert result['scope']=='tax' and result['status']=='no_evidence'
    assert not result['evidence'] and 'thuế' in result['answer'].casefold()
    tax={**ROWS[0],'id':'tax','metadata':{'topic_number':33}}
    pipeline=Pipeline([*ROWS,tax],config())
    result=pipeline.answer('Khai thuế sai?',filters={'topic_number':34})
    assert result['status']=='no_evidence' and not result['evidence']
    with TestClient(create_app(pipeline)) as client:
        assert 'tax' in client.get('/api/v1/legal/status').json()['scope']


def test_rental_question_is_not_misclassified_as_tax():
    pipeline=Pipeline(ROWS,config())
    assert pipeline.answer('Hop dong cho thue nha cua cong ty?')['scope']=='commerce'


def test_colloquial_tax_fraud_expands_search_without_changing_user_question():
    tax={**ROWS[0], 'id':'tax','metadata':{'topic_number':33},
         'article_title':'Hành vi khai sai dẫn đến thiếu số tiền thuế phải nộp',
         'content':'Hành vi khai sai dẫn đến thiếu số tiền thuế phải nộp.'}
    result=Pipeline([*ROWS,tax],config()).answer('Khai khống thuế bị phạt như thế nào?')
    assert result['question']=='Khai khống thuế bị phạt như thế nào?'
    assert 'khai sai' in result['query_expansion']['retrieval_query']
    assert 'trốn thuế' in result['query_expansion']['retrieval_query']


def test_forbid_external_generation_endpoint():
    c=config(); c['generation']={'mode':'ollama','base_url':'https://api.openai.com','model':'x'}
    with pytest.raises(ValueError): Pipeline(ROWS,c)


def test_classifier_low_confidence_uses_rules():
    class LowConfidence:
        def predict(self,*args): return {'label':'out_of_scope','confidence':0.2}
    p=Pipeline(ROWS,config()); p.classifier=LowConfidence()
    result=p.answer('Mức phạt hợp đồng thương mại?')
    assert result['scope']=='commerce'
    assert result['classifier']['mode']=='rule_fallback'


def test_nli_failure_is_warning_not_crash():
    class BrokenNLI:
        def predict(self,*args): raise RuntimeError('model failed')
    p=Pipeline(ROWS,config(),generator=lambda q,e:'Nội dung [E1].');p.nli=BrokenNLI()
    result=p.answer('Mức phạt hợp đồng thương mại?')
    assert result['status']=='answered'
    assert result['audit']['l2']['status']=='unavailable'


def test_nli_warning_does_not_block_answer():
    class Contradiction:
        def predict(self,*args): return {'label':'contradiction','confidence':0.9}
    p=Pipeline(ROWS,config(),generator=lambda q,e:'Nội dung [E1].');p.nli=Contradiction()
    result=p.answer('Mức phạt hợp đồng thương mại?')
    assert result['status']=='answered'
    assert result['audit']['l2']['status']=='warning'


def test_exact_precedent_reference_is_not_split_into_generic_numbers():
    decoy={**ROWS[0],'id':'decoy','content':'Tra cứu Án lệ 44/2021/AL ' * 20}
    result=Pipeline(ROWS+[decoy],config()).answer('Tra cứu Án lệ 44/2021/AL')
    assert list(result['evidence'].values())[0]['id']=='c'
    assert all(r['law_id']=='L3' for r in result['evidence'].values())


def test_classifier_runtime_error_falls_back():
    class Broken:
        def predict(self,*args): raise RuntimeError('failure')
    p=Pipeline(ROWS,config()); p.classifier=Broken()
    assert p.answer('Doanh nghiệp')['classifier']['mode']=='rule_fallback'
