from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
import unicodedata
from fastapi.testclient import TestClient
import pytest
from test_documents import row
from vietlegal.api import create_app
from vietlegal.documents import DocumentLibrary
from vietlegal.text_search import TextSearch, snippet


def searcher(tmp_path):
    rows=[row('a',content='Điều 1. 😀\n1. Doanh nghiệp được đăng ký.\n2. Quyền khác.',metadata={'publication_date':'2026-01-01','enterprise_domain':'business'}),
          row('b','Điều 2',content='Doanh nghiệp phải đăng ký thay đổi.'),
          row('c',date='2025-01-01',content='Doanh nghiệp đăng ký.'),
          row('u',date=None,content='Quyền doanh nghiệp chưa rõ ngày.'),
          row('x',doc_type='precedent',metadata={},content='Doanh nghiệp bị chặn.'),
          row('old',content='Doanh nghiệp cũ',metadata={'retrieval_status':'superseded_extraction','corrected_record_id':'a'})]
    lib=DocumentLibrary(rows)
    return TextSearch(lib,tmp_path),rows


def test_grouping_dated_and_undated_sources_and_exclusions(tmp_path):
    s,rows=searcher(tmp_path);before=deepcopy(rows)
    hits=s.search('doanh nghiep')
    assert hits['total_sections']==4 and hits['total_groups']==3
    assert sorted(g['matching_sections'] for g in hits['results'])==[1,1,2]
    assert not {x['record_id'] for g in hits['results'] for x in g['sections']} & {'x','old'}
    assert s.options()['undated_records']==1
    assert rows==before


def test_phrase_all_words_metadata_filters_and_exact_article(tmp_path):
    s,_=searcher(tmp_path)
    assert s.search('doanh nghiệp đăng ký')['total_sections']==1
    assert s.search('doanh nghiệp đăng ký',mode='all')['total_sections']==3
    assert s.search(article='ĐIỀU 2')['total_sections']==1
    assert s.search('doanh',area='business')['total_sections']==1
    assert s.search('doanh',published_from='2026-01-01')['total_sections']==2
    assert s.search('doanh',published_to='2025-12-31')['total_sections']==1
    assert s.search('doanh',source='missing')['total_sections']==0


def test_unicode_highlights_offsets_are_original_and_no_html(tmp_path):
    s,_=searcher(tmp_path);v=s.search('DOANH NGHIEP',area='business')['results'][0]['sections'][0]
    text=s.library.records[v['record_id']]['content'];sn=v['snippet']
    assert ''.join(x['text'] for x in sn['segments'])==text[sn['start']:sn['end']]
    assert sn['anchor']=='p-10' and text[10:].startswith('1.')
    assert [x['text'] for x in sn['segments'] if x['match']]==['Doanh nghiệp']
    for text in ['doanh doanh doanh',unicodedata.normalize('NFD','😀 Doanh nghiệp <script>x</script>')]:
        sn=snippet(text,'doanh doanh' if text.startswith('doanh') else 'doanh nghiep','phrase')
        assert ''.join(x['text'] for x in sn['segments'])==text
        assert any(x['match'] for x in sn['segments'])


def test_cache_identity_changes_on_source_bytes_or_metadata(tmp_path):
    s,rows=searcher(tmp_path)
    assert TextSearch(s.library,tmp_path).path==s.path
    rows[0]['content']+=' đổi'
    assert TextSearch(DocumentLibrary(rows),tmp_path).path!=s.path
    rows[0]['metadata']['publication_date']='2024-01-01'
    assert TextSearch(DocumentLibrary(rows),tmp_path).path!=s.path


@pytest.mark.parametrize('args',[{}, {'query':'!'}, {'query':'doanh','published_from':'2026-02-31'},
    {'query':'doanh','published_from':'2026-02-01','published_to':'2025-01-01'}, {'query':'doanh','area':'bad'},
    {'article':'   '},{'query':'doanh','article':'!!!'}])
def test_invalid_requests_are_explained(tmp_path,args):
    s,_=searcher(tmp_path)
    with pytest.raises(ValueError):s.search(**args)


def test_pagination_and_open_record_hashes(tmp_path):
    s,_=searcher(tmp_path)
    first=s.search('doanh',limit=1);second=s.search('doanh',offset=1,limit=1)
    assert first['results'][0]['id']!=second['results'][0]['id']
    for group in first['results']:
        for item in group['sections']:
            original=s.library.section(group['id'],item['record_id'])
            assert item['content_sha256']==sha256(original['content'].encode()).hexdigest()
    group=next(g for g in s.search('doanh')['results'] if g['matching_sections']==2)
    assert len(s.search('doanh',document_id=group['id'],section_offset=1)['results'][0]['sections'])==1


def test_api_does_not_construct_neural_pipeline(tmp_path,monkeypatch):
    s,_=searcher(tmp_path)
    app=create_app(SimpleNamespace(records=[],config={}))
    app.state.document_library=s.library;app.state.text_search=s
    with TestClient(app) as c:
        assert c.get('/api/v1/legal/search/options').json()['indexed_records']==4
        assert c.get('/api/v1/legal/search?q=doanh').json()['total_sections']==4
        for query in ['q=doanh&mode=unsafe','q=doanh&offset=-1','q=doanh&published_from=bad','q=doanh&area=bad','q=%22OR%22%3B']:
            response=c.get('/api/v1/legal/search?'+query)
            assert response.status_code in {200,422}


def test_article_codes_preserve_separate_numeric_components(tmp_path):
    lib=DocumentLibrary([row('eleven','Điều 11'),row('nested','Điều 1.1'),
                         row('code','Điều 33.4.LQ.142'),row('other','Điều 334.LQ.142')])
    s=TextSearch(lib,tmp_path)
    for query,expected in [('Dieu11','eleven'),('Điều 1.1','nested'),('DIEU33.4.LQ.142','code')]:
        hits=s.search(article=query)
        assert hits['total_sections']==1
        assert hits['results'][0]['sections'][0]['record_id']==expected
