from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import pytest
from scripts.import_foundations import foundation_articles
from scripts.audit_legal_data import audit
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import load_registry,publication_status
from vietlegal.law_identities import read_identities,matches_identity
from vietlegal.pipeline import Pipeline,rule_scope
from tests.test_pipeline import config
ROOT=Path(__file__).resolve().parents[1]

def test_nfd_and_inserted_articles_preserve_original_text_and_offsets():
    lines=[('Điều 1. Phạm vi',1),('Điều 2. NFD heading',2),('Điều 2a. Bổ sung',3),
           ('Điều 2b. Tiếp theo',4),('“Điều 3. Quoted text”',5),('Điều 3. Hiệu lực',6)]
    result=foundation_articles(lines)
    assert [r['number'] for r in result]==['1','2','2a','2b','3']
    assert result[1]['parts']==['Điều 2. NFD heading']
    assert result[1]['start']==2 and result[3]['end']==5

@pytest.fixture(scope='module')
def sources():
    rows=sum((read_official_laws(ROOT/p) for p in ['official/enterprise_laws.jsonl','official/legal_updates_20261027.jsonl','official/foundations_20261028.jsonl']),[])
    return rows,load_registry(ROOT/'official/legal_registry_20261028.json',rows)

def test_verified_structure_includes_inserted_articles(sources):
    rows,_=sources;credit=[r for r in rows if r['law_id']=='100/VBHN-VPQH']
    assert len(credit)==213
    assert {r['article'] for r in credit}=={f'Điều {n}' for n in range(1,211)}|{'Điều 198a','Điều 198b','Điều 198c'}
    geology=[r for r in rows if r['law_id']=='53/VBHN-VPQH']
    assert len(geology)==115 and any(r['article']=='Điều 85d' for r in geology)
    for artifact in ('foundations_20261028','legal_updates_20261027'):
        records=read_official_laws(ROOT/f'official/{artifact}.jsonl')
        manifest=json.loads((ROOT/f'official/{artifact}.manifest.json').read_text(encoding='utf-8'))
        for source in manifest['sources']:
            document=[r for r in records if r['law_id']==source['number']]
            assert len(document)==source['articles']
            assert document[-1]['article']=='Điều '+source['last_article']

def test_original_article_effective_date_overrides_inconsistent_portal_metadata(sources):
    rows,registry=sources;row=next(r for r in rows if r['law_id']=='20/2023/QH15')
    status=publication_status(row,registry)
    assert status['effective_from']=='2024-07-01'
    assert '22/06/2023' in status['note'] and 'Điều 52' in status['note']
    assert any(r['kind']=='amends' and r['source_publication_date']=='2026-03-16' for r in status['relations_in'])
    assert any(r['source_number']=='116/2025/QH15' for r in status['relations_in'])

def test_consolidation_discloses_later_amendment_without_silently_rewriting_text(sources):
    rows,registry=sources
    for number in ('42/VBHN-VPQH','86/VBHN-VPQH'):
        row=next(r for r in rows if r['law_id']==number);content=row['content']
        status=publication_status(row,registry)
        assert 'Chưa tích hợp sửa đổi' in status['note']
        assert status['effective_from'] is None and row['content']==content

def test_reused_consolidated_numbers_require_date_in_relationship(sources,tmp_path):
    rows,registry=sources;bad=deepcopy(registry)
    next(r for r in bad['relations'] if r['source_number']=='42/VBHN-VPQH')['source_publication_date']='2020-03-16'
    target=tmp_path/'registry.json';data=json.dumps(bad).encode();target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),
        'documents':len(bad['documents']),'relations':len(bad['relations'])}),encoding='utf-8')
    with pytest.raises(ValueError,match='dated publication'):load_registry(target,rows)

def test_inventory_title_identity_does_not_confuse_law_with_resolution():
    identities=read_identities(ROOT/'official/law_identities.json')
    identity=next(i for i in identities if i['number']=='54/2010/QH12')
    row={'id':'law','doc_type':'law','law_id':'54/2010/QH12','law_name':'(Điều 1 Luật số 54/2010/QH12)',
         'content':'Quy định','source':'phapdien','metadata':{}}
    assert matches_identity(row,identity)
    wrong={**row,'law_name':'(Điều 1 Nghị quyết số 54/2010/QH12)'}
    assert not matches_identity(wrong,identity)
    area=next(a for a in audit([row,wrong],identities)['areas'] if a['key']=='dispute')
    match=next(r for r in area['foundation_checklist'] if r['title']=='Luật Trọng tài thương mại')
    assert match['publication_matches'][0]['records']==1
    ordinance=next(i for i in identities if i['number']=='28/2005/PL-UBTVQH11')
    assert matches_identity({**row,'law_id':ordinance['number'],'law_name':'(Điều 1 Pháp lệnh số 28/2005/PL-UBTVQH11)'},ordinance)

@pytest.mark.parametrize('question,scope',[
 ('Doanh nghiệp kinh doanh dịch vụ môi giới dữ liệu có điều kiện gì?','personal_data'),
 ('Điều kiện thành lập sàn dữ liệu?','personal_data'),
 ('Quy định cấp phép khai thác khoáng sản đất hiếm?','resources'),
 ('Công ty kinh doanh dịch vụ việc làm cần giấy phép gì?','social_insurance')])
def test_new_foundation_intents(question,scope):assert rule_scope(question)==scope

def routing_engine():
    rows=[{'id':str(n),'law_id':'test-'+str(n),'doc_type':'law','source':'phapdien',
           'law_name':'Hải quan','article':'Điều 1','article_title':'Quy định',
           'content':'khai hải quan bằng giấy hoặc điện tử','metadata':{'topic_number':n,'subject_title_vi':'Hải quan'}} for n in (26,33,34)]
    engine=Pipeline(rows,config());captured=[]
    engine.search=lambda q,k,filters: captured.append(filters) or []
    return engine,captured

def test_customs_procedure_routing_respects_explicit_law_filter_and_tax_scope():
    engine,captured=routing_engine()
    result=engine.answer('Doanh nghiep khai hai quan bang giay hay dien tu?')
    assert captured[-1]['topic_number']==(26,) and result['routing_policy']=='customs_procedure_primary_subject'
    engine.answer('Doanh nghiep khai hai quan bang giay hay dien tu?',filters={'law_id':'test-33'})
    assert set(captured[-1]['topic_number'])=={26,33,34}
    assert rule_scope('Thuế nhập khẩu khi khai hải quan thế nào?')=='tax'
    engine.answer('Doanh nghiệp nhập khẩu hàng hóa có điều kiện gì?')
    assert set(captured[-1]['topic_number'])=={26,33,34}
