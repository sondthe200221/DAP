from copy import deepcopy
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from vietlegal.api import create_app
from vietlegal.documents import DocumentLibrary
from vietlegal.editions import mark_superseded_extractions
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import load_registry,annotate_records
from vietlegal.controlled_mix import compose,digest,read_mix_catalog
ROOT=Path(__file__).resolve().parents[1]
NAMES=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')


@pytest.fixture(scope='module')
def sources():
    rows=mark_superseded_extractions(sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in NAMES),[]))
    rows=annotate_records(rows,load_registry(ROOT/'official/legal_registry_release_20261028.json',rows))
    catalog=read_mix_catalog(ROOT/'official/controlled_mix_20261030.json',rows)
    return rows,catalog


def write(tmp_path,v):
    p=tmp_path/'mix.json';raw=(json.dumps(v,ensure_ascii=False)+'\n').encode();p.write_bytes(raw)
    p.with_suffix('.manifest.json').write_text(json.dumps({'sha256':digest(raw.decode()),'entries':len(v['entries']),'operations':sum(len(e['operations']) for e in v['entries'])}),encoding='utf-8');return p


def record(rows,article):return next(r for r in rows if r['law_id']=='168/2025/NĐ-CP' and r['article']=='Điều '+str(article))
def render(lib,row,date='2026-07-23',procedure='received_since_amendment'):
    return lib.mix.render(lib.by_record[row['id']],row['id'],date,procedure)


def test_release_has_scoped_reproducible_changes_without_source_mutation(sources):
    rows,catalog=sources;before=deepcopy(catalog);hashes={r['id']:digest(r['content']) for r in rows};lib=DocumentLibrary(rows,mix=catalog)
    assert len(lib.mix.scopes()['scopes'])==4 and sum(len(e['operations']) for e in catalog['entries'])==5
    for n in [4,12,17,37]:
        row=record(rows,n);result=render(lib,row)
        assert result['content_sha256']==digest(result['content'])
        assert result['content']==''.join(s['text'] for s in result['segments'])
        assert result['applicability_certified'] is False and result['complete_legal_history_verified'] is False
        for s in result['segments']:
            if s['kind']=='separator':assert s['text']=='\n' and s['record_id'] is None
            else:
                original=lib.records[s['record_id']]
                assert original['content'][s['source_start']:s['source_end']]==s['text']
                assert s['source_sha256']==digest(original['content']) and s['reference']['record_id']==original['id']
    assert all(digest(r['content'])==hashes[r['id']] for r in rows) and catalog==before


def test_addition_replacement_and_repeal_preserve_reviewed_scope(sources):
    rows,catalog=sources;lib=DocumentLibrary(rows,mix=catalog);row=record(rows,4);result=render(lib,row)
    assert 'không đứng tên thay người khác' in result['content'] and '\n7. Cơ quan đăng ký' in result['content'] and '\n8. Đối với công ty' in result['content']
    # Unchanged clauses 2–6 are copied exactly, including original OCR spacing.
    start=row['content'].index('\n2. ')
    assert row['content'][start:] in result['content']
    assert result['content'].count('1. Người thành lập')==1
    replaced=render(lib,record(rows,17));assert replaced['segments'][0]['record_id']!=record(rows,17)['id']
    repealed=render(lib,record(rows,37));assert repealed['status']=='repealed_draft' and repealed['content']=='' and repealed['segments']==[]
    assert repealed['changes'][0]['before']==record(rows,37)['content'] and repealed['changes'][0]['applied']


@pytest.mark.parametrize('date,procedure,status,has_content',[
 ('2025-06-30','unknown','before_base_effective',False),('2025-07-01','unknown','base_draft',True),
 ('2026-07-22','unknown','base_draft',True),('2026-07-23','unknown','needs_transition_context',False),
 ('2026-07-23','received_since_amendment','mixed_draft',True),
 ('2026-07-23','pending_before_regular','transitional_base_draft',True),
 ('2026-07-23','pending_before_dissolution_or_suspension','mixed_draft',True),
 ('2026-10-28','received_since_amendment','mixed_draft',True),('2026-10-29','received_since_amendment','beyond_review_cutoff',False),
 ('2026-07-22','received_since_amendment','case_date_conflict',False)])
def test_date_and_transition_boundaries_fail_closed(sources,date,procedure,status,has_content):
    rows,catalog=sources;lib=DocumentLibrary(rows,mix=catalog);row=record(rows,4);result=render(lib,row,date,procedure)
    assert result['status']==status and (result['content'] is not None)==has_content
    if not has_content:assert result['segments']==[] and not result.get('content_sha256')
    if status in {'base_draft','transitional_base_draft'}:
        assert result['content']==row['content'] and all(not c['applied'] for c in result['changes'])


def test_unreviewed_relations_dates_and_foreign_editions_do_not_inherit_mix(sources):
    rows,catalog=sources;r=deepcopy(record(rows,4));r['metadata']['legal_status']['relations_in'].append({'kind':'amends','source_number':'other','effective_from':'2026-07-01','evidence':{}})
    modified=[r if old['id']==r['id'] else old for old in rows];lib=DocumentLibrary(modified,mix=catalog)
    assert render(lib,r)['status']=='unreviewed_relation'
    other={**r,'id':'another-edition','metadata':{**r['metadata'],'publication_date':'2024-01-01'}}
    lib=DocumentLibrary(rows+[other],mix=catalog);assert render(lib,other)['status']=='unsupported'
    assert render(lib,record(rows,5))['status']=='unsupported'
    for date in ['2026-02-31','2026-7-01','2026-07-23T00:00:00']:
        with pytest.raises(ValueError):render(lib,record(rows,4),date)


def test_unclosed_quote_boundary_is_explicitly_bound_to_original_next_heading(sources):
    rows,catalog=sources;e=next(e for e in catalog['entries'] if e['base']['article']=='Điều 12')
    fragment=e['operations'][0]['replacement_source']
    assert fragment['boundary_review']['basis']=='pinned_docx_next_article_heading'
    result=render(DocumentLibrary(rows,mix=catalog),record(rows,12))
    assert result['content'].endswith('còn hiệu lực của người ủy quyền.')


@pytest.mark.parametrize('field',['base_hash','source_hash','offset','before','prefix','overlap','result','quote','date','transition','inventory','review','foreign_source'])
def test_tampered_catalog_rejected_even_with_updated_manifest(sources,tmp_path,field):
    rows,catalog=sources;v=deepcopy(catalog);e=v['entries'][0];o=e['operations'][0]
    if field=='base_hash':e['base']['content_sha256']='wrong'
    elif field=='source_hash':o['evidence']['content_sha256']='wrong'
    elif field=='offset':o['start']+=1
    elif field=='before':o['before']='wrong'
    elif field=='prefix':o['prefix']='Invented legal text'
    elif field=='overlap':e['operations'].append(deepcopy(o))
    elif field=='result':e['result_sha256']='wrong'
    elif field=='quote':o['replacement_source']['boundary_review']['basis']='guess'
    elif field=='date':v['amendment_effective_from']='2026-07-22'
    elif field=='transition':v['transition_evidence']=[]
    elif field=='inventory':v['reviewed_amendment_articles']=v['reviewed_amendment_articles'][:-1]
    elif field=='review':v['applicability_certified']=True
    elif field=='foreign_source':o['replacement_source']['record_id']=record(rows,17)['id']
    with pytest.raises(ValueError):read_mix_catalog(write(tmp_path,v),rows)


def test_compose_offsets_are_unicode_codepoints_and_overlaps_rejected():
    base={'id':'b','content':'😀 A\r\n2. B'};new={'id':'n','content':'Ớ mới'}
    op={'id':'x','start':2,'end':3,'kind':'replacement','replacement_source':{'record_id':'n','start':0,'end':5},'prefix':'','suffix':''}
    text,segments=compose(base,[op],{'b':base,'n':new});assert text=='😀 Ớ mới\r\n2. B' and ''.join(s['text'] for s in segments)==text
    with pytest.raises(ValueError):compose(base,[op,{**op,'id':'other'}],{'b':base,'n':new})


def test_mix_api_is_model_independent_and_keeps_errors_separate(sources,monkeypatch):
    import vietlegal.api as api
    rows,catalog=sources;lib=DocumentLibrary(rows,mix=catalog);row=record(rows,4);doc=lib.by_record[row['id']]
    monkeypatch.setattr(api,'load_snapshot',lambda:(rows,{'data':{'controlled_mix':str(ROOT/'official/controlled_mix_20261030.json')}},{}))
    monkeypatch.setattr(api,'load_pipeline',lambda:pytest.fail('MIX must not initialize models'))
    with TestClient(create_app()) as c:
        assert len(c.get('/api/v1/legal/mix/scopes').json()['scopes'])==4
        url=f'/api/v1/legal/documents/{doc}/mix';q={'record_id':row['id'],'as_of':'2026-07-23'}
        assert c.get(url,params=q).json()['status']=='needs_transition_context'
        assert c.get(url,params={**q,'procedure':'received_since_amendment'}).json()['status']=='mixed_draft'
        assert c.get(url,params={**q,'record_id':'missing'}).status_code==404
        assert c.get(url,params={**q,'as_of':'2026-02-31'}).status_code==422
        assert c.get(url,params={**q,'procedure':'guess'}).status_code==422
        assert c.get(url).status_code==422
