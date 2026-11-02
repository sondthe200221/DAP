"""Verify textual search and original-source bindings through the deployed proxy."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter
from concurrent.futures import ThreadPoolExecutor
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.text_search import words


def check(base_url,load=False):
    checks=[];samples=[];cache={}
    def require(name,condition):
        if not condition:raise AssertionError(name)
        checks.append(name)
    with httpx.Client(base_url=base_url,trust_env=False,timeout=180) as c:
        def get(path,**params):
            r=c.get('/api/v1/legal/'+path,params=params);r.raise_for_status();return r.json()
        options=get('search/options')
        require('eligible_index_count',options['indexed_records']==70417)
        require('known_and_unknown_publication_dates',options['dated_records']==3044 and options['undated_records']==67373)
        queries=[{'q':'chi phí được trừ','source':'official_gazette_law','article':'Điều 9','area':'tax'},
                 {'q':'chi phi duoc tru','source':'official_gazette_law','article':'Điều 9','area':'tax'},
                 {'q':'thanh toán không dùng tiền mặt','source':'official_gazette_law','area':'tax'},
                 {'article':'Điều 33.4.LQ.142','source':'phapdien'},
                 {'q':'ngân hàng','published_from':'2026-09-01','published_to':'2026-09-30'},
                 {'q':'hợp đồng','mode':'all','doc_type':'law'},
                 {'q':'doanh nghiệp','limit':2}]
        results=[]
        for qi,query in enumerate(queries):
            start=perf_counter();value=get('search',**query);elapsed=1000*(perf_counter()-start)
            require(f'query_{qi}_has_hits',value['total_sections']>0)
            for group in value['results']:
                if query.get('source'):require(f'query_{qi}_source_{group["id"]}',group['source']==query['source'])
                if query.get('doc_type'):require(f'query_{qi}_type_{group["id"]}',group['doc_type']==query['doc_type'])
                if query.get('published_from'):require(f'query_{qi}_date_{group["id"]}',query['published_from']<=group['publication_date']<=query['published_to'])
                for hit in group['sections']:
                    rid=hit['record_id']
                    if rid not in cache:cache[rid]=get(f'documents/{group["id"]}/sections/{rid}')
                    source=cache[rid];sn=hit['snippet']
                    require('source_hash_'+rid,sha256(source['content'].encode()).hexdigest()==hit['content_sha256'])
                    require('verbatim_snippet_'+rid,''.join(s['text'] for s in sn['segments'])==source['content'][sn['start']:sn['end']])
                    anchor=int(sn['anchor'][2:]);require('source_line_anchor_'+rid,anchor==0 or source['content'][anchor-1]=='\n')
                    resolved=get('documents/by-record/'+rid)
                    require('publication_membership_'+rid,resolved['document_id']==group['id'] and resolved['record_id']==rid)
                    require('no_retired_or_unverified_'+rid,source.get('metadata',{}).get('retrieval_status')!='superseded_extraction' and
                            (source['doc_type']!='precedent' or source['metadata'].get('precedent_verification')=='verified'))
                    if query.get('article'):require('exact_article_'+rid,words(source['article'])==words(query['article']))
            samples.append({'params':query,'total_sections':value['total_sections'],'total_groups':value['total_groups'],'elapsed_ms':round(elapsed,2)})
            results.append(value)
        require('accented_and_unaccented_identical',results[0]=={**results[1],'query':results[0]['query']})
        require('known_tax_article_present',any(h['record_id']=='4ad3fefcb23102cebb84692f8d0e1b60' for g in results[0]['results'] for h in g['sections']))
        before=get('search',q='chi phí được trừ',source='official_gazette_law',article='Điều 9',area='tax',published_to='2025-12-31')
        require('publication_date_filter_excludes_unknown_and_newer',before['total_groups']==2)
        first=results[-1];second=get('search',q='doanh nghiệp',limit=2,offset=2)
        require('group_pagination_disjoint',not {g['id'] for g in first['results']} & {g['id'] for g in second['results']})
        for g in first['results']:
            if g['matching_sections']>5:
                detail=get('search',q='doanh nghiệp',document_id=g['id'],section_offset=5)
                require('group_drilldown_paginates',detail['total_groups']==1 and detail['results'][0]['section_offset']==5)
                break
        require('unknown_source_empty',get('search',q='doanh nghiệp',source='missing')['total_sections']==0)
        for params in [{'q':'a','mode':'bad'},{'q':'a','offset':-1},{'q':'a','published_from':'2026-02-31'},
                       {'q':'a','published_from':'2026-02-01','published_to':'2025-01-01'},{'q':'a','area':'bad'},
                       {'article':'   '},{'q':'doanh','article':'!!!'},{}]:
            require('invalid_parameters_'+json.dumps(params),c.get('/api/v1/legal/search',params=params).status_code==422)
        require('no_match_empty',get('search',q='vietlegalzznocorpusmatch20261102')['total_sections']==0)
    bench=None
    if load:
        def request(i):
            with httpx.Client(base_url=base_url,trust_env=False,timeout=60) as client:
                start=perf_counter();r=client.get('/api/v1/legal/search',params=queries[i%len(queries)]);r.raise_for_status()
                return 1000*(perf_counter()-start)
        with ThreadPoolExecutor(max_workers=4) as pool:timings=sorted(pool.map(request,range(28)))
        bench={'requests':28,'concurrency':4,'errors':0,'p50_ms':round(timings[len(timings)//2],2),'p95_ms':round(timings[int(.95*len(timings))],2),
               'includes_network_and_json_response':True,'includes_initial_index_build':False,'production_capacity_certified':False}
    return {'checks_passed':len(checks),'transport':base_url,'indexed_records':options['indexed_records'],
            'distinct_source_sections_verified':len(cache),'samples':samples,'load_probe':bench,
            'models_required':False,'legal_correctness_certified':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base-url',default='http://127.0.0.1:5273/backend-api');p.add_argument('--output',type=Path,required=True);p.add_argument('--load',action='store_true');a=p.parse_args()
    value=check(a.base_url,a.load);a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8') as f:f.write(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in value.items() if k!='samples'},ensure_ascii=False))
