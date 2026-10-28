from copy import deepcopy
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from vietlegal.api import create_app
from vietlegal.temporal import temporal_context,assess_temporal
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import load_registry,annotate_records
from vietlegal.pipeline import Pipeline
from tests.test_pipeline import ROWS,config
ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture(scope='module')
def rows():
    rows=sum((read_official_laws(ROOT/f'official/{name}.jsonl') for name in (
        'enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028')),[])
    return annotate_records(rows,load_registry(ROOT/'official/legal_registry_guidance_20261028.json',rows))

def codes(value):return {f['code'] for f in value['observations']}

def test_repeal_boundary_does_not_rewrite_historical_sources(rows):
    old={'doc_type':'law','law_id':'23/2021/NĐ-CP','metadata':{'legal_status':{
        'relations_in':[r for row in rows if row['law_id']=='352/2025/NĐ-CP' for r in row['metadata']['legal_status']['relations_out'] if r['target_number']=='23/2021/NĐ-CP'][:1]}}}
    before=deepcopy(old)
    assert 'repeals_after' in codes(assess_temporal(old,temporal_context('2025-12-31')))
    assert 'repeals_by_date' in codes(assess_temporal(old,temporal_context('2026-01-01')))
    assert old==before

def test_retroactive_general_date_is_not_overridden_by_publication_date(rows):
    row=next(r for r in rows if r['law_id']=='141/2026/NĐ-CP')
    result=assess_temporal(row,temporal_context('2026-02-01','2026-10-28'))
    assert {'publication_after_date','general_date_reached'}<=codes(result)
    assert 'general_date_not_reached' not in codes(result)
    assert result['applicability_determined'] is False

def test_consolidation_and_later_amendments_keep_distinct_dates(rows):
    row=next(r for r in rows if r['law_id']=='86/VBHN-VPQH')
    result=assess_temporal(row,temporal_context('2026-06-30'))
    assert {'consolidation_no_independent_date','consolidation_amendment_after'}<=codes(result)
    assert 'consolidation_amendment_by_date' in codes(assess_temporal(row,temporal_context('2026-07-01')))

def test_future_general_date_and_staged_procedures(rows):
    row=next(r for r in rows if r['law_id']=='318/2025/NĐ-CP')
    assert 'general_date_not_reached' in codes(assess_temporal(row,temporal_context('2025-12-31')))
    result=assess_temporal(row,temporal_context('2026-01-01'))
    assert {'general_date_reached','article_specific_dates_require_review'}<=codes(result)
    assert result['current_validity']=='not_fully_verified'

def test_unverified_precedent_and_review_cutoff_are_not_certified():
    c=temporal_context('2027-01-01','2026-10-28')
    assert c['beyond_review_cutoff'] is True
    assert {'non_statutory_source','beyond_review_cutoff'}<=codes(assess_temporal(ROWS[2],c))
    assert 'general_date_unknown' in codes(assess_temporal(ROWS[0],c))

def test_partial_or_invalid_source_dates_are_not_compared_lexically():
    row={**ROWS[0],'metadata':{'legal_status':{'publication_date':'2027','effective_from':'2026-02-30'}}}
    result=assess_temporal(row,temporal_context('2026-01-01'))
    assert codes(result)=={'general_date_unknown'}

def test_opt_in_date_keeps_source_order_content_and_default_contract():
    p=Pipeline(ROWS,config());original=deepcopy(p.records)
    default=p.answer('Mức phạt hợp đồng thương mại?')
    dated=p.answer('Mức phạt hợp đồng thương mại?',as_of='2026-01-01')
    assert 'temporal_context' not in default
    assert [r['id'] for r in default['evidence'].values()]==[r['id'] for r in dated['evidence'].values()]
    assert [r['excerpt'] for r in default['evidence'].values()]==[r['excerpt'] for r in dated['evidence'].values()]
    assert all('temporal_assessment' in r['metadata'] for r in dated['evidence'].values())
    assert p.records==original

@pytest.mark.parametrize('value',['2026-02-30','2026-1-01','20260101','2026-01-01T00:00:00Z',0,True,''])
def test_api_rejects_invalid_or_ambiguous_dates(value):
    with TestClient(create_app(Pipeline(ROWS,config()))) as c:
        assert c.post('/api/v1/legal/chat',json={'message':'Hợp đồng thương mại?','as_of':value}).status_code==422

def test_chat_and_sse_carry_same_selected_date():
    with TestClient(create_app(Pipeline(ROWS,config()))) as c:
        body={'message':'Mức phạt hợp đồng thương mại?','as_of':'2026-01-01'}
        answer=c.post('/api/v1/legal/chat',json=body).json()['answer']
        stream=c.post('/api/v1/legal/chat/stream',json=body)
    assert answer['temporal_context']['as_of']=='2026-01-01'
    result=json.loads(next(line[6:] for line in stream.text.splitlines() if line.startswith('data: ') and '"answer"' in line))
    assert result['answer']['temporal_context']==answer['temporal_context']
    assert result['answer']['evidence']['E1']['metadata']['temporal_assessment']['as_of']=='2026-01-01'
