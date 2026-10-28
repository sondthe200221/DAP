from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from vietlegal.api import create_app
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import load_registry,annotate_records,publication_status
from vietlegal.publications import publication_library,official_url,FILE_HOSTS
ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture(scope='module')
def sources():
    rows=sum((read_official_laws(ROOT/f'official/{name}.jsonl') for name in (
        'enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028')),[])
    registry=load_registry(ROOT/'official/legal_registry_guidance_20261028.json',rows)
    return rows,registry

def test_pinned_guidance_boundaries_and_originals(sources):
    rows,_=sources
    manifest=json.loads((ROOT/'official/guidance_20261028.manifest.json').read_text(encoding='utf-8'))
    assert manifest['records']==134 and len(manifest['sources'])==4
    for s in manifest['sources']:
        articles=[r for r in rows if r['law_id']==s['number']]
        assert [r['article'] for r in articles]==[f'Điều {i}' for i in range(1,s['articles']+1)]
        assert articles[-1]['article']=='Điều '+s['last_article']
        assert all(r['author']=='Chính phủ' for r in articles)
        assert all('TM. CHÍNH PHỦ' not in r['content'] and 'Nơi nhận:' not in r['content'] for r in articles)
    registration=next(r for r in rows if r['law_id']=='318/2025/NĐ-CP' and r['article']=='Điều 1')
    assert 'Điều 1. Phạm vi điều chỉnh\nNghị định này' in registration['content']

def test_amended_decree_and_staged_procedures_are_disclosed(sources):
    rows,registry=sources
    original=next(r for r in rows if r['law_id']=='165/2025/NĐ-CP')
    status=publication_status(original,registry)
    assert status['current_validity']=='not_fully_verified'
    assert any(r['source_number']=='356/2025/NĐ-CP' and r['kind']=='amends' for r in status['relations_in'])
    assert 'chưa tự hợp nhất' in status['note']
    registration=next(r for r in rows if r['law_id']=='318/2025/NĐ-CP')
    status=publication_status(registration,registry)
    assert status['effective_from']=='2026-01-01'
    assert '01/07/2026' in status['note'] and '01/01/2027' in status['note'] and 'Điều 25' in status['note']
    assert len(registry['documents'])==25 and len(registry['relations'])==33

def test_applicability_note_must_be_bound_to_its_document(sources,tmp_path):
    rows,registry=sources;bad=deepcopy(registry)
    document=next(d for d in bad['documents'] if d['number']=='318/2025/NĐ-CP')
    document['applicability_notes'][0]['evidence']['record_id']=rows[0]['id']
    path=tmp_path/'registry.json';data=json.dumps(bad).encode();path.write_bytes(data)
    path.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),
        'documents':len(bad['documents']),'relations':len(bad['relations'])}))
    with pytest.raises(ValueError,match='applicability evidence'):load_registry(path,rows)

def test_library_groups_publications_and_exposes_only_pinned_official_files(sources):
    rows,registry=sources;library=publication_library(annotate_records(rows,registry))
    assert len(library)==36 and sum(r['article_count'] for r in library)==2628
    assert len({r['id'] for r in library})==36
    for p in library:
        assert p['attachments'] and p['annexes_indexed'] is False
        assert all(official_url(f['url'],FILE_HOSTS) for f in p['attachments'])
    first=deepcopy(rows[0]);first['metadata']['source_file_url']='https://congbao.chinhphu.vn.evil.test/file.pdf'
    assert publication_library([first])[0]['attachments']==[]
    assert publication_library([{**first,'source_url':'https://evil.test/page'}])==[]
    assert publication_library([{**first,'source':'phapdien'}])==[]
    assert not official_url('https://user:pass@congbao.chinhphu.vn/x',FILE_HOSTS)
    assert not official_url('https://congbao.chinhphu.vn:evil/x',FILE_HOSTS)

def test_publication_endpoint_returns_source_originals(sources):
    rows,registry=sources
    with TestClient(create_app(SimpleNamespace(records=annotate_records(rows,registry)))) as client:
        response=client.get('/api/v1/legal/publications')
    assert response.status_code==200 and len(response.json()['publications'])==36
    registration=next(p for p in response.json()['publications'] if p['number']=='318/2025/NĐ-CP')
    assert registration['article_count']==25 and '01/01/2027' in registration['note']

def test_relationship_labels_never_certify_current_validity(sources):
    rows,registry=sources
    for number,expected in [('165/2025/NĐ-CP','amendment_provision'),
                            ('74/2025/QH15','guidance_linked'),
                            ('352/2025/NĐ-CP','dates_crosschecked'),
                            ('86/VBHN-VPQH','amendment_provision')]:
        row=next(r for r in rows if r['law_id']==number)
        status=publication_status(row,registry)
        assert status['relationship_status']==expected and status['current_validity']=='not_fully_verified'
    old={'doc_type':'law','law_id':'23/2021/NĐ-CP','metadata':{}}
    assert publication_status(old,registry)['relationship_status']=='replacement_provision'
