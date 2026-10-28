import copy
from hashlib import sha256
import json
from pathlib import Path
import pytest
from scripts.prepare_legal_update_sources import articles_from_lines
from scripts.audit_legal_data import audit,FOUNDATIONS
from vietlegal.domains import DOMAINS
from vietlegal.legal_registry import load_registry,publication_status
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture(scope='module')
def data():
    rows=read_official_laws(ROOT/'official/enterprise_laws.jsonl')+read_official_laws(ROOT/'official/legal_updates_20261027.jsonl')
    registry=load_registry(ROOT/'official/legal_registry.json',rows)
    return rows,registry

def test_multipart_registration_and_amendments_preserved(data):
    rows,_=data
    registration=[r for r in rows if r['law_id']=='168/2025/NĐ-CP']
    assert {r['article'] for r in registration}=={f'Điều {i}' for i in range(1,125)}
    assert len(registration[0]['metadata']['source_files'])==2
    amendment=[r for r in rows if r['law_id']=='296/2026/NĐ-CP']
    assert len(amendment)==22
    assert any('Điều 17' in r['content'] for r in amendment)
    assert len([r for r in rows if r['law_id']=='91/2025/QH15'])==39

def test_spaced_heading_and_quoted_amendment_are_not_new_articles():
    parts=[('Điều 1. Sửa đổi',1),('“Điều 2. Nội dung bên trong”',2),
           ('Đ iều 2. Hiệu lực',3),('Nơi nhận:',4),('Phụ lục I',5)]
    result=articles_from_lines(parts)
    assert len(result)==2 and result[1]['number']=='2'
    assert '“Điều 2. Nội dung bên trong”' in result[0]['parts']
    assert 'Nơi nhận:' not in result[1]['parts']

def test_partial_repeal_exceptions_and_unknown_do_not_certify_current_law(data):
    _,registry=data
    old={'law_id':'38/2019/QH14','doc_type':'law','metadata':{}}
    status=publication_status(old,registry)
    assert status['document_affected_by_repeal']
    relation=status['relations_in'][0]
    assert relation['kind']=='repeals_with_transitional_exceptions'
    assert 'Điều 53' in relation['note']
    assert status['current_validity']=='not_fully_verified'
    unknown=publication_status({'law_id':'unseen','doc_type':'law'},registry)
    assert unknown['effective_from'] is None and unknown['checked_on'] is None
    assert unknown['review_status']=='unverified'

def test_consolidation_date_is_not_effective_date(data):
    rows,registry=data
    row=next(r for r in rows if r['law_id']=='114/VBHN-VPQH')
    status=publication_status(row,registry)
    assert status['publication_date']=='2026-05-20'
    assert status['effective_from'] is None
    assert status['date_scope']=='consolidation_has_no_independent_effective_date'
    wrong=copy.deepcopy(row);wrong['metadata']['publication_date']='2020-05-20'
    assert publication_status(wrong,registry)['review_status']=='unverified'
    wrong['metadata'].pop('publication_date')
    assert publication_status(wrong,registry)['review_status']=='unverified'

def test_registry_drift_and_changed_evidence_fail_closed(data,tmp_path):
    rows,_=data
    changed=copy.deepcopy(rows)
    next(r for r in changed if r['law_id']=='108/2025/QH15' and r['article']=='Điều 52')['content']+='changed'
    with pytest.raises(ValueError,match='evidence mismatch'):load_registry(ROOT/'official/legal_registry.json',changed)
    target=tmp_path/'legal_registry.json'
    target.write_bytes((ROOT/'official/legal_registry.json').read_bytes()+b' ')
    target.with_suffix('.manifest.json').write_bytes((ROOT/'official/legal_registry.manifest.json').read_bytes())
    with pytest.raises(ValueError,match='hash mismatch'):load_registry(target,rows)

def test_inventory_covers_all_domains_without_claiming_completeness(data):
    assert set(FOUNDATIONS)=={d.key for d in DOMAINS}
    rows,_=data;result=audit(rows)
    assert len(result['areas'])==38 and result['fully_verified_current_domains']==0
    assert result['duplicates_removed']==0
    assert all(a['next_actions'] for a in result['areas'])
