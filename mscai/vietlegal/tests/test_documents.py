from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from vietlegal.documents import DocumentLibrary,outline
from vietlegal.api import create_app

def row(id,article='Điều 1',date='2026-01-01',**extra):
    return {'id':id,'source':'official_gazette_law','doc_type':'law','law_id':'44/VBHN-VPQH',
        'law_name':'Luật mẫu','article':article,'article_title':article+'. Nội dung',
        'source_url':'https://congbao.chinhphu.vn/example','content':article+'\n1. Khoản một.\na) Điểm thứ nhất.\n2. Khoản hai.',
        'metadata':{'publication_date':date},**extra}

def test_publication_identity_separates_reused_numbers_dates_and_origins():
    rows=[row('a'),row('b','Điều 2'),row('c',date='2025-01-01'),
        row('d',source_url='https://congbao.chinhphu.vn/another')]
    lib=DocumentLibrary(rows)
    assert len(lib.documents)==3
    assert lib.by_record['a']==lib.by_record['b']!=lib.by_record['c']
    assert lib.by_record['d']!=lib.by_record['a']
    assert all(d['completeness']=='not_certified' for d in lib.documents.values())

def test_subject_collections_and_undated_consolidations_never_silently_merge():
    rows=[row('a',source='phapdien',law_id='36/2005/QH11',metadata={'subject_id':'one'}),
        row('b',source='phapdien',law_id='36/2005/QH11',metadata={'subject_id':'two'}),
        row('c',source='phapdien',metadata={}),row('d',source='phapdien',metadata={})]
    assert len(DocumentLibrary(rows).documents)==4

def test_number_without_year_and_reused_number_across_document_kinds_stay_separate():
    def pd(identity,number,note):
        return row(identity,source='phapdien',law_id=number,metadata={'subject_id':'one','source_note_text':note})
    rows=[pd('a','74/CP','(Điều 1 Nghị định số 74/CP)'),pd('b','74/CP','(Điều 2 Nghị định số 74/CP)'),
        pd('c','12/2020/QH14','(Điều 1 Luật số 12/2020/QH14)'),
        pd('d','12/2020/QH14','(Điều 1 Nghị quyết số 12/2020/QH14)'),
        pd('e','12/2020/QH14','(Điều 2 Luật số 12/2020/QH14)')]
    lib=DocumentLibrary(rows)
    assert len(lib.documents)==4 and lib.by_record['c']==lib.by_record['e']
    assert lib.by_record['c']!=lib.by_record['d'] and lib.by_record['a']!=lib.by_record['b']

def test_repaired_sources_resolve_without_exposing_retired_text_and_unverified_precedents():
    rows=[row('old',metadata={'retrieval_status':'superseded_extraction','corrected_record_id':'new'}),row('new'),
        row('bad',doc_type='precedent',metadata={})]
    lib=DocumentLibrary(rows);resolution=lib.resolve('old')
    assert resolution['corrected_from']=='old' and resolution['record_id']=='new'
    assert lib.resolve('bad') is None
    assert lib.section(resolution['document_id'],'old') is None

def test_reader_keeps_source_text_and_unicode_layout_offsets():
    content='Điều 1. 😀\r\n1. Khoản một\r\na) Điểm thứ nhất\n2. Khoản hai'
    r=row('a',content=content);before=deepcopy(r);lib=DocumentLibrary([r])
    value=lib.section(lib.by_record['a'],'a')
    assert value['content']==content and value['content_sha256']==sha256(content.encode()).hexdigest()
    assert len(value['outline'])==3 and r==before
    for p in value['outline']:
        assert content[p['start']:p['end']].strip().startswith(p['label'])

def test_order_search_pagination_and_unsafe_source_urls():
    lib=DocumentLibrary([row('a','Điều 10'),row('b','Điều 2'),row('c','Điều 1'),
        row('evil',source_url='javascript:alert(1)')])
    result=lib.search('44/VBHN-VPQH',limit=1)
    assert result['total']==2 and len(result['results'])==1
    toc=lib.documents[lib.by_record['a']]['toc'];assert [t['article'] for t in toc]==['Điều 1','Điều 2','Điều 10']
    assert lib.documents[lib.by_record['evil']]['source_url'] is None
    assert lib.search('KHÔNG TỒN TẠI')['total']==0

def test_api_reader_is_model_independent_and_section_membership_is_checked(monkeypatch):
    import vietlegal.api as api
    rows=[row('a'),row('b',date='2025-01-01')]
    monkeypatch.setattr(api,'load_snapshot',lambda:(rows,{},{}))
    monkeypatch.setattr(api,'load_pipeline',lambda:pytest.fail('Reader must not load AI models'))
    with TestClient(create_app()) as client:
        results=client.get('/api/v1/legal/documents?q=44/VBHN-VPQH&limit=1').json()
        assert results['total']==2 and len(results['results'])==1
        d=client.get('/api/v1/legal/documents/by-record/a').json()['document_id']
        assert client.get('/api/v1/legal/documents/'+d).json()['toc'][0]['record_id']=='a'
        assert client.get(f'/api/v1/legal/documents/{d}/sections/a').json()['content']==rows[0]['content']
        assert client.get(f'/api/v1/legal/documents/{d}/sections/b').status_code==404
        assert client.get('/api/v1/legal/documents/by-record/missing').status_code==404
        assert client.get('/api/v1/legal/documents?limit=999').status_code==422
        assert client.get('/api/v1/legal/documents?offset=-1').status_code==422
        assert client.get('/api/v1/legal/documents?doc_type=unknown').status_code==422
