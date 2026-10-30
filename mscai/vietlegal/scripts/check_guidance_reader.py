"""Acceptance for guidance links and exact parallel-reading sources via Next proxy."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.build_guidance_catalog import NAMES
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]


def check(base='http://127.0.0.1:5273/backend-api'):
    checks=0;samples=[]
    def require(name,ok):
        nonlocal checks
        if not ok:raise ValueError('Guidance acceptance: '+name)
        checks+=1
    rows=sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in NAMES),[]);by={r['id']:r for r in rows}
    catalog=json.loads((ROOT/'official/guidance_links_20261030.json').read_text(encoding='utf-8'))
    with httpx.Client(base_url=base,trust_env=False,timeout=180) as c:
        path='/api/v1/legal/documents'
        def get(url):r=c.get(url);r.raise_for_status();return r.json()
        def resolve(rid):return get(path+'/by-record/'+rid)
        def guidance(ref):return get(f"{path}/{ref['document_id']}/guidance?record_id={ref['record_id']}")
        cache={}
        def section(ref):
            rid=ref['record_id']
            if rid not in cache:
                value=get(f"{path}/{ref['document_id']}/sections/{rid}");expected=by[rid]
                require('exact_source_'+rid,value['content']==expected['content'] and value['content_sha256']==sha256(expected['content'].encode()).hexdigest())
                cache[rid]=value
            return cache[rid]
        for rel in catalog['relationships']:
            source=resolve(rel['evidence']['record_id']);out=guidance(source)
            item=next(i for i in out['items'] if i['id']==rel['id'])
            require('outgoing_'+rel['id'],item['direction']=='guided_instrument' and not item['applicability_certified'])
            for field in ['evidence','date_evidence']:
                proof=item[field];ref=proof['reader_reference'];value=section(ref)
                require('proof_'+rel['id']+'_'+field,proof['anchor'] in value['content'] and proof['content_sha256']==sha256(by[proof['record_id']]['content'].encode()).hexdigest())
            for m in rel['mappings']:
                left=resolve(m['target_record_id']);right=resolve(m['source_record_id'])
                incoming=next(i for i in guidance(left)['items'] if i['id']==rel['id'])
                match=next(x for x in incoming['matched_sections'] if x['reference']['record_id']==m['source_record_id'])
                require('incoming_article_'+m['source_record_id']+m['target_record_id'],incoming['scope_level']=='article_reference' and incoming['edition_match']=='exact_publication' and match['evidence']['anchor']==m['evidence']['anchor'])
                reverse=next(i for i in guidance(right)['items'] if i['id']==rel['id'])
                require('reverse_article_'+m['source_record_id']+m['target_record_id'],any(x['reference']['record_id']==m['target_record_id'] for x in reverse['matched_sections']))
                section(left);section(right)
                samples.append({'left':left,'right':right,'relationship_id':rel['id'],'left_number':rel['target']['number'],
                    'right_number':rel['source']['number'],'left_article':by[m['target_record_id']]['article'],'right_article':by[m['source_record_id']]['article']})
        primary=next(r for r in rows if r['law_id']=='67/2025/QH15' and r['article']=='Điều 1')
        ref=resolve(primary['id']);general=guidance(ref)
        require('unmapped_article_only_document_relations',len(general['items'])==2 and all(not i['matched_sections'] and i['scope_level']=='document_relation' for i in general['items']))
        consolidated=next(r for r in rows if r['law_id']=='42/VBHN-VPQH' and r['article']=='Điều 18')
        result=guidance(resolve(consolidated['id']))
        require('consolidated_base_instrument_warning',any(i['edition_match']=='base_instrument_only' and not i['matched_sections'] for i in result['items']))
        empty=next(r for r in rows if r['law_id']=='44/VBHN-VPQH' and r['article']=='Điều 1')
        require('empty_is_not_no_guidance_claim',guidance(resolve(empty['id']))['items']==[])
        require('unknown_document_404',c.get(path+'/missing/guidance').status_code==404)
        require('wrong_member_404',c.get(f"{path}/{ref['document_id']}/guidance?record_id={consolidated['id']}").status_code==404)
        require('overlong_record_422',c.get(f"{path}/{ref['document_id']}/guidance?record_id="+'x'*201).status_code==422)
    return {'transport':'production Next.js proxy','checks_passed':checks,'relationships_verified':len(catalog['relationships']),
        'article_references_verified':len(samples),'unique_source_sections_verified':len(cache),'samples':samples,
        'model_required_for_feature':False,'applicability_certified':False,'realtime':False,'source_text_modified':False}


if __name__=='__main__':
    value=check();out=ROOT/'reports/guidance_reader_20261030';out.mkdir(parents=True,exist_ok=True)
    (out/'deployed_verification.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in value.items() if k!='samples'}))
