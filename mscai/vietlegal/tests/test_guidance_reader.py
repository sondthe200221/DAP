from copy import deepcopy
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from vietlegal.api import create_app
from vietlegal.documents import DocumentLibrary
from vietlegal.editions import annotate_editions,mark_superseded_extractions,read_editions
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import annotate_records,load_registry
from vietlegal.guidance import digest,read_guidance,reference_articles

ROOT=Path(__file__).resolve().parents[1]
NAMES=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')


@pytest.fixture(scope='module')
def source():
    rows=mark_superseded_extractions(sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in NAMES),[]))
    rows=annotate_records(rows,load_registry(ROOT/'official/legal_registry_release_20261028.json',rows))
    editions=read_editions(ROOT/'official/edition_catalog_20261028.json',ROOT/'official/publication_page_audit_20261028.json',rows)
    rows=annotate_editions(rows,editions)
    catalog=read_guidance(ROOT/'official/guidance_links_20261030.json',rows)
    return rows,catalog


def write(tmp_path,catalog):
    p=tmp_path/'links.json';raw=(json.dumps(catalog,ensure_ascii=False)+'\n').encode();p.write_bytes(raw)
    p.with_suffix('.manifest.json').write_text(json.dumps({'sha256':digest(raw.decode()),'relationships':len(catalog['relationships']),
        'article_references':sum(len(r['mappings']) for r in catalog['relationships'])}),encoding='utf-8');return p


def find(rows,number,article):return next(r for r in rows if r['law_id']==number and r['article']==article and r['metadata'].get('retrieval_status')!='superseded_extraction')


@pytest.mark.parametrize('text,expected',[
 ('Điều 19',{'Điều 19'}),('các điều 4, 13, 14 và 15',{'Điều 4','Điều 13','Điều 14','Điều 15'}),
 ('khoản 2 Điều 8 và khoản 3 Điều 12',{'Điều 8','Điều 12'}),('Điều 36 và Điều 38',{'Điều 36','Điều 38'}),
 ('khoản 3 và điểm b',set()),('Điều 198a',{'Điều 198a'})])
def test_reference_numbers_do_not_confuse_article_clause_or_prefix(text,expected):
    assert reference_articles(text)==expected


def test_pinned_catalog_and_exact_article_links_are_bidirectional(source):
    rows,catalog=source;before=deepcopy(catalog);lib=DocumentLibrary(rows,guidance=catalog)
    assert len(catalog['relationships'])==8 and sum(len(r['mappings']) for r in catalog['relationships'])==22
    law=find(rows,'67/2025/QH15','Điều 9');data=lib.guidance.for_document(lib.by_record[law['id']],law['id'])
    direct=[i for i in data['items'] if i['scope_level']=='article_reference'];assert len(direct)==1
    item=direct[0];assert item['source_number']=='20/2026/TT-BTC'
    ref=item['matched_sections'][0]['reference'];guide=lib.records[ref['record_id']]
    assert guide['law_id']=='20/2026/TT-BTC' and guide['article']=='Điều 3'
    reverse=lib.guidance.for_document(ref['document_id'],ref['record_id'])
    back=next(i for i in reverse['items'] if i['id']==item['id'])
    assert back['direction']=='guided_instrument' and back['matched_sections'][0]['reference']['record_id']==law['id']
    assert all(not i['applicability_certified'] for i in data['items']) and data['realtime'] is False
    assert catalog==before


def test_unmapped_article_retains_document_relation_without_guessed_pair(source):
    rows,catalog=source;lib=DocumentLibrary(rows,guidance=catalog);r=find(rows,'67/2025/QH15','Điều 1')
    value=lib.guidance.for_document(lib.by_record[r['id']],r['id'])
    assert len(value['items'])==2 and all(i['scope_level']=='document_relation' and not i['matched_sections'] for i in value['items'])


def test_same_article_number_in_another_edition_never_inherits_mapping(source):
    rows,catalog=source;law=find(rows,'67/2025/QH15','Điều 9')
    other={**law,'id':'other-edition','metadata':{**law['metadata'],'publication_date':'2024-01-01'}}
    lib=DocumentLibrary(rows+[other],guidance=catalog)
    assert lib.guidance.for_document(lib.by_record['other-edition'],'other-edition')['items']==[]


def test_consolidation_and_phapdien_are_explicitly_weaker_bindings(source):
    rows,catalog=source;lib=DocumentLibrary(rows,guidance=catalog)
    consolidated=find(rows,'42/VBHN-VPQH','Điều 18');value=lib.guidance.for_document(lib.by_record[consolidated['id']],consolidated['id'])
    assert value['items'][0]['edition_match']=='base_instrument_only' and value['items'][0]['matched_sections']==[]
    raw=find(rows,'67/2025/QH15','Điều 9');pd={**raw,'id':'pd','source':'phapdien','metadata':{}}
    lib=DocumentLibrary(rows+[pd],guidance=catalog);value=lib.guidance.for_document(lib.by_record['pd'],'pd')
    assert all(i['edition_match']=='number_only_unverified_edition' and not i['matched_sections'] for i in value['items'])


def test_repaired_date_evidence_links_to_active_prefix_without_losing_audit_hash(source):
    rows,catalog=source;lib=DocumentLibrary(rows,guidance=catalog);r=find(rows,'20/2026/TT-BTC','Điều 3')
    result=lib.guidance.for_document(lib.by_record[r['id']],r['id']);proof=result['items'][0]['date_evidence']
    assert proof['reader_reference']['corrected_from']=='ed5650a378196ac7671f5cba00f62686'
    assert proof['reader_reference']['record_id']=='127b9b7460efe56ed59734fe11da5ad6'
    assert proof['anchor'] in lib.records[proof['reader_reference']['record_id']]['content']


@pytest.mark.parametrize('tamper', ['source_date','source_hash','target_date','marker','reference','mapping_target','mapping_hash','date','scope','duplicate','review'])
def test_catalog_drift_rejected_even_with_fresh_manifest(source,tmp_path,tamper):
    rows,catalog=source;value=deepcopy(catalog);rel=value['relationships'][0]
    if tamper=='source_date':rel['source']['publication_date']='2024-01-01'
    elif tamper=='source_hash':rel['evidence']['content_sha256']='wrong'
    elif tamper=='target_date':rel['target']['publication_date']='2024-01-01'
    elif tamper=='marker':rel['target_title_anchor']='Luật không tồn tại'
    elif tamper=='reference':rel['mappings'][0]['reference_text']='Điều 19'
    elif tamper=='mapping_target':rel['mappings'][0]['target_record_id']=find(rows,'67/2025/QH15','Điều 19')['id']
    elif tamper=='mapping_hash':rel['mappings'][0]['target_content_sha256']='wrong'
    elif tamper=='date':rel['effective_from']='2027-01-01'
    elif tamper=='scope':rel['mappings'][0]['scope']='whole_article_equivalent'
    elif tamper=='duplicate':rel['mappings']*=2
    elif tamper=='review':value['applicability_certified']=True
    with pytest.raises(ValueError):read_guidance(write(tmp_path,value),rows)


def test_membership_empty_and_api_are_model_independent(source,monkeypatch):
    import vietlegal.api as api
    rows,catalog=source;lib=DocumentLibrary(rows,guidance=catalog);r=find(rows,'67/2025/QH15','Điều 9');doc=lib.by_record[r['id']]
    with pytest.raises(KeyError):lib.guidance.for_document(doc,'missing')
    with pytest.raises(KeyError):lib.guidance.for_document('missing')
    no_guidance=DocumentLibrary(rows);assert no_guidance.guidance.for_document(doc,r['id'])['items']==[]
    monkeypatch.setattr(api,'load_snapshot',lambda:(rows,{'data':{'guidance_links':str(ROOT/'official/guidance_links_20261030.json')}},{}))
    monkeypatch.setattr(api,'load_pipeline',lambda:pytest.fail('Guidance must not initialize models'))
    with TestClient(create_app()) as c:
        url=f'/api/v1/legal/documents/{doc}/guidance'
        assert c.get(url,params={'record_id':r['id']}).json()['items'][0]['scope_level']=='article_reference'
        assert c.get(url+'?record_id=missing').status_code==404
        assert c.get('/api/v1/legal/documents/missing/guidance').status_code==404
        assert c.get(url+'?record_id='+'x'*201).status_code==422
