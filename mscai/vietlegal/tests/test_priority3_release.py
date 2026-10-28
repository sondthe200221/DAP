from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from vietlegal.api import create_app
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import load_registry,annotate_records
from vietlegal.editions import read_editions,annotate_editions,mark_superseded_extractions
from vietlegal.provision_history import parse_history
from vietlegal.provision_rules import annotate_rules
from vietlegal.retrieval import matches,BM25Retriever
from vietlegal.pipeline import eligible_evidence,Pipeline
from vietlegal.temporal import temporal_context,assess_temporal
from vietlegal.source_selection import prefer_sources
from vietlegal.supplements import load_supplements
from tests.test_pipeline import config
ROOT=Path(__file__).resolve().parents[1]
NAMES=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')

@pytest.fixture(scope='module')
def release():
    rows=sum((read_official_laws(ROOT/f'official/{name}.jsonl') for name in NAMES),[])
    rows=mark_superseded_extractions(rows)
    registry=load_registry(ROOT/'official/legal_registry_release_20261028.json',rows)
    rows=annotate_records(rows,registry)
    editions=read_editions(ROOT/'official/edition_catalog_20261028.json',ROOT/'official/publication_page_audit_20261028.json',rows)
    rows=annotate_rules(annotate_editions(rows,editions),ROOT/'official/provision_rules_20261028.json')
    cfg={'data':{'supplement_records':str(ROOT/'official/supplements_20261028.jsonl'),
        'legal_registry':str(ROOT/'official/legal_registry_release_20261028.json'),
        'edition_catalog':str(ROOT/'official/edition_catalog_20261028.json'),
        'publication_audit':str(ROOT/'official/publication_page_audit_20261028.json')}}
    supp,pubs,search=load_supplements(cfg,rows)
    return rows,registry,editions,supp,pubs,search

def test_every_curated_publication_has_page_identity_and_preamble_evidence(release):
    rows,registry,editions,*_=release
    assert len(editions['editions'])==len(registry['documents'])==39
    assert len(registry['relations'])==34
    assert all(r['metadata'].get('edition_info') for r in rows)
    assert all(r['metadata']['legal_status']['current_validity']=='not_fully_verified' for r in rows)
    for number in ('42/VBHN-VPQH','86/VBHN-VPQH'):
        row=next(r for r in rows if r['law_id']==number)
        assert not row['metadata']['legal_status']['version_cautions']
        assert 'Lời dẫn bản hợp nhất đã liệt kê' in row['metadata']['legal_status']['note']
        assert any(c['number']=='116/2025/QH15' for c in row['metadata']['edition_info']['components'])

def test_future_components_are_not_promoted_as_a_fully_current_edition(release):
    rows,*_=release
    for number,date in [('143/2026/VBHN-LQ-VPQH','2026-12-01'),('150/2026/VBHN-LQ-VPQH','2027-01-01'),('160/2026/VBHN-LQ-VPQH','2027-03-01')]:
        row=next(r for r in rows if r['law_id']==number)
        result=assess_temporal(row,temporal_context('2026-10-28'))
        assert any(f['code']=='edition_component_after' and f['date']==date for f in result['observations'])

def test_annex_corrections_preserve_auditable_originals_but_disable_search(release):
    rows,*_=release;by={r['id']:r for r in rows}
    corrections=[r for r in rows if r['metadata'].get('source_correction')]
    assert len(corrections)==2
    for r in corrections:
        c=r['metadata']['source_correction'];old=by[c['supersedes_record_id']]
        assert sha256(old['content'].encode()).hexdigest()==c['original_content_sha256']
        assert old['content'].startswith(r['content']) and len(old['content'])>len(r['content'])
        assert not eligible_evidence(old) and not matches(old,{}) and eligible_evidence(r)
        assert r['metadata']['source_position_end']<old['metadata']['source_position_end']
        assert not any(line.startswith(('Phụ lục','PHỤ LỤC','Mẫu số')) for line in r['content'].splitlines())
    bad=deepcopy(rows);next(r for r in bad if r['metadata'].get('source_correction'))['content']='Forged non-prefix'
    with pytest.raises(ValueError,match='Unsafe extraction'):mark_superseded_extractions(bad)

def test_source_note_dates_are_claims_with_exact_offsets_not_certification():
    note='(Điều 12 Nghị định số 28/2015/NĐ-CP, có hiệu lực thi hành kể từ ngày 01/05/2015, có nội dung được sửa đổi bởi Điều 1 Nghị định số 61/2020/NĐ-CP có hiệu lực thi hành kể từ ngày 15/07/2020)'
    row={'id':'x','source':'phapdien','doc_type':'law','law_id':'28/2015/NĐ-CP','content':'Original text','metadata':{'source_note_text':note},'source_url':'https://phapdien.moj.gov.vn/'}
    h=parse_history(row)
    assert h['primary_date_claim']['date']=='2015-05-01' and h['change_date_claims'][0]['date']=='2020-07-15'
    assert h['historical_text_reconstructed'] is False and 'not_independently' in h['review_level']
    for claim in [h['primary_date_claim'],*h['change_date_claims']]:assert note[claim['start']:claim['end']]==claim['anchor']
    assert parse_history({**row,'law_id':'other'})['primary_date_claim'] is None

def test_footnotes_forms_and_annexes_are_separate_source_types(release):
    rows,_,_,supp,pubs,search=release
    assert len(supp)==1746 and len(pubs)==39
    assert not ({r['id'] for r in supp}&{r['id'] for r in rows})
    hits=search.search('Đơn đề nghị hưởng trợ cấp thất nghiệp',5,{'law_id':'374/2025/NĐ-CP','content_kind':('form','annex')})
    assert hits and all(r['metadata']['content_kind'] in {'form','annex'} for r in hits)
    assert hits[0]['article_title'].startswith('Mẫu số 10 ·')
    assert not search.search('zzzznonexistentqwerty',5)
    assert all(r['metadata']['extraction_scope']=='supplement_text_not_fillable_layout_or_independent_legal_rule' for r in supp)

def row(identity,start=None,incoming=None,edition=None,article='Điều 1'):
    return {'id':identity,'doc_type':'law','law_id':identity,'article':article,'content':'Legal text','metadata':{'legal_status':{
        'effective_from':start,'relations_in':incoming or []},**({'edition_info':edition} if edition else {})}}

def test_date_preference_keeps_unknown_and_transitional_sources():
    old=row('old',incoming=[{'kind':'repeals_with_transitional_exceptions','effective_from':'2026-01-01','source_number':'new','evidence':None}])
    unknown=row('unknown');new=row('new','2026-01-01');future=row('future','2027-01-01')
    original=deepcopy([old,unknown,new,future]);context=temporal_context('2026-10-28')
    result=prefer_sources([old,unknown,new,future],4,context)
    assert [r['id'] for r in result]==['unknown','new','old','future']
    assert context['ranking_changed'] and context['unknown_sources_excluded'] is False
    assert [old,unknown,new,future]==original
    assert all(r['metadata']['source_preference']['applicability_certified'] is False for r in result)
    assert [r['id'] for r in prefer_sources([old,new],2,temporal_context('2026-10-28'),True)]==['old','new']

def test_default_snapshot_policy_and_request_opt_out():
    old=row('old-law',incoming=[{'kind':'repeals','effective_from':'2026-01-01','source_number':'new-law','evidence':None}])
    new=row('new-law','2026-01-01')
    for r in (old,new):
        r.update(source='phapdien',law_name='Thương mại',article_title='Mức phạt')
        r['metadata'].update(topic_number=34,subject_title_vi='Thương mại')
    cfg=config();cfg['retrieval']['source_policy']='reviewed_date_preference';cfg['data_quality']={'as_of':'2026-10-28'}
    p=Pipeline([old,new],cfg);p.search=lambda q,k,filters:[old,new]
    answer=p.answer('Mức phạt hợp đồng thương mại?',prefer_by_date=True)
    assert answer['temporal_context']['date_origin']=='review_snapshot'
    assert answer['evidence']['E1']['law_id']=='new-law'
    with TestClient(create_app(p)) as c:
        plain=c.post('/api/v1/legal/chat',json={'message':'Mức phạt hợp đồng thương mại?','prefer_by_date':False}).json()['answer']
        assert plain['evidence']['E1']['law_id']=='old-law' and plain['temporal_context']['ranking_changed'] is False

def test_wrong_provision_date_is_rejected_even_if_artifact_hash_is_updated(release,tmp_path):
    rows,*_=release
    value=json.loads((ROOT/'official/provision_rules_20261028.json').read_text(encoding='utf-8'))
    value['rules'][0]['not_before']='2030-01-01'
    raw=json.dumps(value).encode();p=tmp_path/'rules.json';p.write_bytes(raw)
    p.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(raw).hexdigest(),'rules':len(value['rules'])}))
    with pytest.raises(ValueError,match='date is not present'):annotate_rules(rows,p)

def test_component_date_cannot_drift_from_its_preamble_anchor(release,tmp_path):
    rows,*_=release
    value=json.loads((ROOT/'official/edition_catalog_20261028.json').read_text(encoding='utf-8'))
    next(e for e in value['editions'] if e['components'])['components'][0]['effective_from']='2030-01-01'
    raw=json.dumps(value,ensure_ascii=False).encode();p=tmp_path/'editions.json';p.write_bytes(raw)
    p.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(raw).hexdigest(),'editions':39}))
    with pytest.raises(ValueError,match='component date/identity'):
        read_editions(p,ROOT/'official/publication_page_audit_20261028.json',rows)

def test_newer_edition_preference_never_promotes_an_unrelated_article():
    def edition(when):return {'family_id':'same','publication_date':when,'components':[]}
    a=row('a','2025-01-01',edition=edition('2025-01-01'),article='Điều 2')
    b=row('b','2025-01-01',edition=edition('2025-03-01'))
    c=row('c','2025-01-01',edition=edition('2025-09-01'))
    assert [r['id'] for r in prefer_sources([a,b,c],3,temporal_context('2026-01-01'))]==['a','c','b']

def test_article_dates_and_conditional_clause_dates_are_not_equated(release):
    rows,*_=release;c=temporal_context('2026-02-01')
    art6=next(r for r in rows if r['law_id']=='318/2025/NĐ-CP' and r['article']=='Điều 6')
    art7=next(r for r in rows if r['law_id']=='318/2025/NĐ-CP' and r['article']=='Điều 7')
    clause=next(r for r in rows if r['law_id']=='142/2025/QH15' and r['article']=='Điều 38')
    assert 'provision_not_started' in {f['code'] for f in assess_temporal(art6,c)['observations']}
    assert 'provision_conditional' in {f['code'] for f in assess_temporal(art7,c)['observations']}
    assert 'provision_not_started' not in {f['code'] for f in assess_temporal(clause,c)['observations']}
    assert 'provision_clause_not_started' in {f['code'] for f in assess_temporal(clause,c)['observations']}

def test_supplement_endpoint_and_archived_record_access(release):
    rows,_,_,supp,pubs,search=release
    p=SimpleNamespace(records=rows,supplements=supp,supplement_search=search,supplement_publications=pubs)
    with TestClient(create_app(p)) as c:
        response=c.post('/api/v1/legal/supplements/search',json={'query':'đơn đề nghị hưởng trợ cấp thất nghiệp','law_id':'374/2025/NĐ-CP'})
        assert response.status_code==200 and response.json()['results']
        assert all(r['metadata']['content_kind']!='editorial_note' for r in response.json()['results'])
        assert c.post('/api/v1/legal/supplements/search',json={'query':'mẫu','kinds':['bad']}).status_code==422
        archived=next(r for r in rows if r['metadata'].get('retrieval_status')=='superseded_extraction')
        assert c.get('/api/v1/legal/records/'+archived['id']).json()['metadata']['corrected_record_id']
        pub=c.get('/api/v1/legal/publications').json()['publications']
        assert len(pub)==39 and sum(r['article_count'] for r in pub)==3042
