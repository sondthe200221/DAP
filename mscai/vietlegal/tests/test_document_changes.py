from copy import deepcopy
from hashlib import sha256
import pytest
from fastapi.testclient import TestClient
from vietlegal.api import create_app
from vietlegal.documents import DocumentLibrary,outline
from vietlegal.document_changes import compare,history,selection


def row(id,text='Điều 1. 😀\r\n1. Một.\r\na) Điểm a.\nb) Điểm b.\n2. Hai.',date='2026-01-01',**metadata):
    return {'id':id,'source':'official_gazette_law','doc_type':'law','law_id':'44/VBHN-VPQH',
        'law_name':'Luật mẫu','article':'Điều 1','article_title':'Điều 1. Nội dung',
        'source_url':'https://congbao.chinhphu.vn/example','content':text,
        'metadata':{'publication_date':date,**metadata}}


def side(lib,r,anchor=None):return {'document_id':lib.by_record[r],'record_id':r,'anchor_id':anchor}


@pytest.mark.parametrize('a,b',[('Một 😀\r\nhai.','Một 😀\n2. Hai!'),('a b','a X b'),('a X b','a b'),('',''),('abc','XYZ'),('giữ  nguyên\tchữ','giữ  nguyên\tchữ')])
def test_diff_reconstructs_both_original_unicode_and_whitespace(a,b):
    rows=[row('a',a),row('b',b,date='2025-01-01')];before=deepcopy(rows);lib=DocumentLibrary(rows)
    value=compare(lib,side(lib,'a'),side(lib,'b'))
    assert ''.join(c['left_text'] for c in value['changes'])==a
    assert ''.join(c['right_text'] for c in value['changes'])==b
    assert value['identical_text']==(a==b)
    assert value['left']['selection_sha256']==sha256(a.encode()).hexdigest()
    assert value['legal_equivalence_verified'] is False and value['legal_repeal_inferred'] is False
    assert rows==before


def test_layout_selection_preserves_child_points_and_codepoint_offsets():
    r=row('a');lib=DocumentLibrary([r]);anchors=outline(r['content'])
    meta,text,_=selection(lib,**side(lib,'a',anchors[0]['id']))
    assert text=='1. Một.\r\na) Điểm a.\nb) Điểm b.\n'
    assert r['content'][meta['start']:meta['end']]==text
    assert selection(lib,**side(lib,'a',anchors[1]['id']))[1]=='a) Điểm a.\n'
    assert selection(lib,**side(lib,'a',anchors[-1]['id']))[1]=='2. Hai.'
    with pytest.raises(ValueError):selection(lib,**side(lib,'a','p-999'))


def test_membership_retired_and_size_limits_are_enforced():
    lib=DocumentLibrary([row('a'),row('b',date='2025-01-01'),row('long','x'*30001),row('tokens','x '*2001),
        row('old',retrieval_status='superseded_extraction',corrected_record_id='a')])
    with pytest.raises(KeyError):selection(lib,lib.by_record['a'],'b')
    with pytest.raises(KeyError):selection(lib,lib.by_record['a'],'old')
    for rid in ['long','tokens']:
        with pytest.raises(ValueError):selection(lib,**side(lib,rid))


def test_family_requires_explicit_catalog_evidence_not_same_number():
    lib=DocumentLibrary([row('a',edition_info={'family_id':'f'}),row('b',date='2025-01-01',edition_info={'family_id':'f'}),row('c',date='2024-01-01')])
    assert compare(lib,side(lib,'a'),side(lib,'b'))['same_catalog_family']
    assert not compare(lib,side(lib,'a'),side(lib,'c'))['same_catalog_family']


def test_whitespace_only_difference_is_explicit_without_changing_source():
    lib=DocumentLibrary([row('a','1. Một\r\nđiểm.'),row('b','1.  Một điểm.',date='2025-01-01')])
    result=compare(lib,side(lib,'a'),side(lib,'b'))
    assert not result['identical_text'] and result['same_non_whitespace_characters']


def test_history_does_not_collapse_distinct_publication_evidence():
    r={'kind':'amends','source_number':'X','target_number':'Y','effective_from':'2027-01-01',
       'source_publication_date':'2026-01-01','evidence':{'record_id':'a','anchor':'Một'}}
    other={**r,'source_publication_date':'2026-02-01','evidence':{'record_id':'b','anchor':'Hai'}}
    lib=DocumentLibrary([row('a',legal_status={'relations_in':[r,other],'relations_out':[r]})])
    assert sum(e['kind']=='amends' for e in history(lib,lib.by_record['a'])['events'])==2


def test_history_preserves_future_unknown_dates_and_proof_without_certifying():
    proof={'record_id':'b','anchor':'Một','source_url':'javascript:alert(1)'}
    relation={'kind':'amends','source_number':'X','target_number':'Y','effective_from':'2028-01-01','evidence':proof}
    status={'effective_from':'2027-01-01','date_evidence':proof,'relations_in':[relation],'relations_out':[relation],
        'version_cautions':[{'effective_from':'2029-01-01','note':'Mốc riêng','evidence':proof}],
        'applicability_notes':[{'note':'Chuyển tiếp','evidence':proof}]}
    lib=DocumentLibrary([row('a',legal_status=status,edition_info={'family_id':'f','components':[{'number':'X','effective_from':'2030-01-01','anchor':'Lời dẫn'}]}),row('b')])
    before=deepcopy(lib.documents);value=history(lib,lib.by_record['a'],'a');events=value['events']
    dates=[e['date'] for e in events if e['date']]
    assert dates==sorted(dates) and dates[-1]=='2030-01-01' and events[-1]['date'] is None
    assert sum(e['kind']=='amends' for e in events)==1
    assert all(not e['applicability_certified'] for e in events)
    general=next(e for e in events if e['kind']=='general_effective')
    assert general['evidence']['source_url'] is None and general['reader_reference']['record_id']=='b'
    assert value['realtime'] is False and value['scope']=='available_snapshot_evidence_not_exhaustive_history'
    assert lib.documents==before


def test_phapdien_claims_are_weak_and_record_scoped():
    r=row('a',provision_history={'primary_date_claim':{'number':'N','date':'2020-01-01','anchor':'Ghi chú'},'change_date_claims':[],
        'review_level':'original_source_note_only_not_independently_crosschecked','note_sha256':'abc'})
    r['source']='phapdien';lib=DocumentLibrary([r]);doc=lib.by_record['a']
    assert not any(e['kind']=='source_note_claim' for e in history(lib,doc)['events'])
    event=next(e for e in history(lib,doc,'a')['events'] if e['kind']=='source_note_claim')
    assert event['review_level']=='original_source_note_only_not_independently_crosschecked'
    assert event['evidence']['note_sha256']=='abc' and event['reader_reference']['record_id']=='a'
    with pytest.raises(KeyError):history(lib,doc,'bad')


def test_api_history_and_comparison_do_not_load_models(monkeypatch):
    import vietlegal.api as api
    rows=[row('a'),row('b',date='2025-01-01'),row('long','x'*30001)]
    monkeypatch.setattr(api,'load_snapshot',lambda:(rows,{},{}))
    monkeypatch.setattr(api,'load_pipeline',lambda:pytest.fail('No models needed'))
    lib=DocumentLibrary(rows)
    with TestClient(create_app()) as c:
        url='/api/v1/legal/documents'
        assert c.get(f"{url}/{lib.by_record['a']}/history?record_id=a").status_code==200
        assert c.get(f"{url}/{lib.by_record['a']}/history?record_id=b").status_code==404
        assert c.get(f'{url}/missing/history').status_code==404
        request={'left':side(lib,'a'),'right':side(lib,'b')}
        assert c.post(url+'/compare',json=request).json()['identical_text']
        request['right']['record_id']='a'
        assert c.post(url+'/compare',json=request).status_code==404
        request['right']=side(lib,'a','p-999')
        assert c.post(url+'/compare',json=request).status_code==422
        request['right']=side(lib,'long')
        assert c.post(url+'/compare',json=request).status_code==422
        assert c.post(url+'/compare',json={}).status_code==422
