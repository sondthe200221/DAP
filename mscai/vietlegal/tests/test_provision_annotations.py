from copy import deepcopy
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from vietlegal.api import create_app
from vietlegal.documents import DocumentLibrary
from vietlegal.editions import mark_superseded_extractions
from vietlegal.official import read_official_laws
from vietlegal.provision_annotations import digest,parse_claim,load_annotations

TEXT=' Điểm này được bổ sung theo quy định tại Điều 3 của Luật số 23/2026/QH16, có hiệu lực kể từ ngày 01 tháng 12 năm 2026.'


def fixture(tmp_path):
    text='Điều 1. 😀\r\n1. Khoản được đọc.\r\n2. Khoản khác.';anchor='1. Khoản được đọc.';start=text.index(anchor)
    row={'id':'target','source':'official_gazette_law','doc_type':'law','law_id':'44/VBHN-VPQH','law_name':'Luật mẫu',
        'article':'Điều 1','article_title':'Điều 1. 😀','content':text,'source_url':'https://congbao.chinhphu.vn/example',
        'metadata':{'publication_date':'2026-01-01','source_position_start':100001,'source_position_end':100003,
            'source_position_unit':'part_times_100000_plus_paragraph','source_files':[{'sha256':'file'}]}}
    proof={'id':'note','source':'official_gazette_law','law_id':row['law_id'],'article':'Chú thích 1','content':TEXT,
        'source_url':row['source_url'],'metadata':{'publication_date':'2026-01-01','original_file_part':1,'footnote_id':'1',
            'original_file_sha256':'file','content_kind':'editorial_note','parent_article_ids':['target'],'reference_paragraphs':[2]}}
    end=start+len(anchor)
    a={'id':digest(f'target|note|{start}|{end}')[:24],'record_id':'target','publication_number':row['law_id'],
       'publication_date':'2026-01-01','content_sha256':digest(text),'start':start,'end':end,'anchor':anchor,
       'source_paragraph':2,'file_sha256':'file','attachment_scope':'xml_reference_paragraph_only',
       'evidence':{'record_id':'note','content_sha256':digest(TEXT)},**parse_claim(TEXT)}
    catalog={'schema_version':1,'review_level':'pinned_publication_editorial_note_not_independent_legal_review','annotations':[a]}
    path=tmp_path/'catalog.json';write(path,catalog)
    return path,catalog,[row],[proof]


def write(path,value):
    raw=(json.dumps(value,ensure_ascii=False)+'\n').encode();path.write_bytes(raw)
    path.with_suffix('.manifest.json').write_text(json.dumps({'sha256':digest(raw.decode()),'annotations':len(value['annotations'])}),encoding='utf-8')


@pytest.mark.parametrize('verb,action',[('sửa đổi, bổ sung','amended'),('sửa đổi','amended'),('bổ sung','added'),('bãi bỏ','repealed')])
def test_parser_uses_only_explicit_single_scope_claim(verb,action):
    value=parse_claim(TEXT.replace('bổ sung',verb,1))
    assert value['action']==action and value['action_label']==verb.capitalize()
    assert value['effective_from']=='2026-12-01' and value['amending_article']=='Điều 3'


@pytest.mark.parametrize('text',[
    'Căn cứ Luật số 23/2026/QH16 có hiệu lực ngày 01 tháng 12 năm 2026.',
    TEXT+TEXT,TEXT.replace('01 tháng 12','31 tháng 02'),TEXT.replace('Điều 3','một số điều'),
    TEXT.replace('Luật số 23/2026/QH16','Luật số 23/2026/QH16 và Luật số 24/2026/QH16'),
    TEXT.replace('bổ sung','dự kiến bổ sung'),TEXT.replace('có hiệu lực','chưa xác định hiệu lực')])
def test_unsupported_uncertain_and_multi_claim_notes_are_not_promoted(text):
    assert parse_claim(text) is None


def test_exact_unicode_crlf_binding_preserves_text_and_future_date(tmp_path):
    path,_,rows,notes=fixture(tmp_path);before=deepcopy((rows,notes));index=load_annotations(path,rows,notes)
    lib=DocumentLibrary(rows,index);doc=lib.documents[lib.by_record['target']];section=lib.section(doc['id'],'target')
    a=section['provision_annotations'][0]
    assert section['content']==rows[0]['content'] and section['content_sha256']==digest(rows[0]['content'])
    assert a['anchor']==rows[0]['content'][a['start']:a['end']] and a['effective_from']=='2026-12-01'
    assert a['applicability_certified'] is False and a['amending_reference'] is None
    assert a['evidence']['text']==TEXT and doc['change_annotation_count']==doc['toc'][0]['change_count']==1
    assert (rows,notes)==before


@pytest.mark.parametrize('field,value',[
    ('record_id','missing'),('publication_date','2025-01-01'),('publication_number','OTHER'),('file_sha256','drift'),
    ('source_paragraph',3),('anchor','sai'),('start',1),('content_sha256','wrong'),('action','repealed'),
    ('effective_from','2027-01-01'),('attachment_scope','whole_article'),('id','fake')])
def test_mapping_drift_is_rejected_even_if_catalog_manifest_is_updated(tmp_path,field,value):
    path,catalog,rows,notes=fixture(tmp_path);catalog['annotations'][0][field]=value;write(path,catalog)
    with pytest.raises(ValueError):load_annotations(path,rows,notes)


def test_proof_hash_duplicate_and_wrong_publication_are_rejected(tmp_path):
    path,catalog,rows,notes=fixture(tmp_path)
    notes[0]['content']+=' Extra.'
    with pytest.raises(ValueError):load_annotations(path,rows,notes)
    path,catalog,rows,notes=fixture(tmp_path);notes[0]['metadata']['publication_date']='2025-01-01'
    with pytest.raises(ValueError):load_annotations(path,rows,notes)
    path,catalog,rows,notes=fixture(tmp_path);catalog['annotations']*=2;write(path,catalog)
    with pytest.raises(ValueError,match='Duplicate'):load_annotations(path,rows,notes)
    path,catalog,rows,notes=fixture(tmp_path);path.write_text('{}',encoding='utf-8')
    with pytest.raises(ValueError):load_annotations(path,rows,notes)


def test_cited_link_requires_one_eligible_official_article(tmp_path):
    path,_,rows,notes=fixture(tmp_path);cited={**rows[0],'id':'amending','law_id':'23/2026/QH16','article':'Điều 3'}
    index=load_annotations(path,rows+[cited],notes);lib=DocumentLibrary(rows+[cited],index)
    assert lib.section(lib.by_record['target'],'target')['provision_annotations'][0]['amending_reference']['record_id']=='amending'
    assert load_annotations(path,rows+[cited,{**cited,'id':'other'}],notes)['target'][0]['amending_record_id'] is None
    retired={**cited,'metadata':{**cited['metadata'],'retrieval_status':'superseded_extraction'}}
    assert load_annotations(path,rows+[retired],notes)['target'][0]['amending_record_id'] is None


def test_annotations_never_transfer_to_another_edition_or_phapdien_record(tmp_path):
    path,_,rows,notes=fixture(tmp_path);other={**rows[0],'id':'other','metadata':{**rows[0]['metadata'],'publication_date':'2025-01-01'}}
    pd={**rows[0],'id':'pd','source':'phapdien'};index=load_annotations(path,rows+[other,pd],notes)
    lib=DocumentLibrary(rows+[other,pd],index)
    for rid in ['other','pd']:
        assert lib.section(lib.by_record[rid],rid)['provision_annotations']==[]


def test_real_release_is_bound_to_all_pinned_source_notes():
    root=Path(__file__).resolve().parents[1]
    names=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')
    rows=mark_superseded_extractions(sum((read_official_laws(root/f'official/{n}.jsonl') for n in names),[]))
    notes=read_official_laws(root/'official/supplements_20261028.jsonl')
    index=load_annotations(root/'official/provision_annotations_20261030.json',rows,notes)
    assert sum(map(len,index.values()))==1358 and len(index)==602
    assert {a['action'] for group in index.values() for a in group}=={'added','amended','repealed','phrase_replaced'}
    assert any(a['amending_record_id'] for group in index.values() for a in group)


def test_reader_api_loads_annotations_without_models(tmp_path,monkeypatch):
    import vietlegal.api as api
    path,_,rows,notes=fixture(tmp_path)
    config={'data':{'provision_annotations':str(path),'supplement_records':'notes'}}
    monkeypatch.setattr(api,'load_snapshot',lambda:(rows,config,{}))
    monkeypatch.setattr(api,'read_official_laws',lambda _:notes)
    monkeypatch.setattr(api,'load_pipeline',lambda:pytest.fail('Reader must not load models'))
    with TestClient(create_app()) as c:
        d=c.get('/api/v1/legal/documents/by-record/target').json()['document_id']
        s=c.get(f'/api/v1/legal/documents/{d}/sections/target').json()
        assert s['provision_annotations'][0]['action']=='added'
        assert c.get('/api/v1/legal/documents/'+d).json()['annotated_section_count']==1
        assert c.get(f'/api/v1/legal/documents/{d}/sections/note').status_code==404
