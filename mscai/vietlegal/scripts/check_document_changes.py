"""Check snapshot history and exact textual diff through the deployed Next proxy."""
from collections import defaultdict
from hashlib import sha256
import json
import re
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]


def check(base='http://127.0.0.1:5273/backend-api'):
    checks=[];samples=[]
    def require(name,ok):
        checks.append({'check':name,'passed':bool(ok)})
        if not ok:raise ValueError(name)
    rows=sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in (
        'enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')),[])
    by={r['id']:r for r in rows}
    families=defaultdict(list)
    with httpx.Client(base_url=base,trust_env=False,timeout=180) as c:
        def get(path):r=c.get(path);r.raise_for_status();return r.json()
        path='/api/v1/legal/documents'
        docs=get(path+'?source=official_gazette_law&limit=50')['results']
        for d in docs:
            doc=get(path+'/'+d['id']);h=get(path+'/'+d['id']+'/history')
            require('snapshot_scope_'+d['id'],h['realtime'] is False and h['scope']=='available_snapshot_evidence_not_exhaustive_history')
            dates=[e['date'] for e in h['events'] if e['date']]
            require('ordered_'+d['id'],dates==sorted(dates))
            for e in h['events']:
                proof=e['evidence'];rid=proof.get('record_id')
                if rid:
                    require('source_proof_'+d['id']+'_'+e['kind'],rid in by and proof.get('anchor','') in by[rid]['content']
                        and proof['content_sha256']==sha256(by[rid]['content'].encode()).hexdigest()
                        and e['reader_reference'] is not None)
            family=(doc.get('edition_info') or {}).get('family_id')
            if family:families[family].append(doc)
        for family,editions in families.items():
            if len(editions)<2:continue
            editions.sort(key=lambda d:d['publication_date']);a,b=editions[0],editions[-1]
            b_articles={t['article']:t for t in b['toc']}
            for ta in a['toc']:
                tb=b_articles.get(ta['article'])
                if not tb or re.sub(r'\s+','',by[ta['record_id']]['content'])==re.sub(r'\s+','',by[tb['record_id']]['content']):continue
                sa=get(f"{path}/{a['id']}/sections/{ta['record_id']}");sb=get(f"{path}/{b['id']}/sections/{tb['record_id']}")
                sides={'left':{'document_id':a['id'],'record_id':ta['record_id']},'right':{'document_id':b['id'],'record_id':tb['record_id']}}
                response=c.post(path+'/compare',json=sides)
                if response.status_code==422:continue
                response.raise_for_status();v=response.json()
                require('diff_A_'+family,''.join(x['left_text'] for x in v['changes'])==sa['content'])
                require('diff_B_'+family,''.join(x['right_text'] for x in v['changes'])==sb['content'])
                require('diff_metadata_'+family,v['same_catalog_family'] and not v['identical_text'] and not v['legal_repeal_inferred'] and not v['legal_equivalence_verified'])
                samples.append({'family':family,'left_number':a['number'],'right_number':b['number'],'article':ta['article'],'request':sides,
                    'left_label':ta['title'],'right_label':tb['title'],'changed_regions':sum(x['kind']!='equal' for x in v['changes'])})
                if sa['outline'] and sb['outline']:
                    sides['left']['anchor_id']=sa['outline'][0]['id'];sides['right']['anchor_id']=sb['outline'][0]['id']
                    response=c.post(path+'/compare',json=sides);response.raise_for_status();v=response.json()
                    for name,section in [('left',sa),('right',sb)]:
                        selected=section['content'][v[name]['start']:v[name]['end']]
                        require('anchor_'+family+'_'+name,''.join(x[name+'_text'] for x in v['changes'])==selected and sha256(selected.encode()).hexdigest()==v[name]['selection_sha256'])
                    # Preserve the full-article request in the review sample.
                    for name in ['left','right']:samples[-1]['request'][name].pop('anchor_id',None)
                break
        require('three_snapshot_families_compared',len(samples)>=3)
        chosen=samples[0]['request'];bad=json.loads(json.dumps(chosen));bad['right']['record_id']=bad['left']['record_id']
        require('cross_publication_membership_rejected',c.post(path+'/compare',json=bad).status_code==404)
        bad=json.loads(json.dumps(chosen));bad['right']['anchor_id']='p-999999999'
        require('missing_anchor_rejected',c.post(path+'/compare',json=bad).status_code==422)
        require('malformed_request_rejected',c.post(path+'/compare',json={}).status_code==422)
        hdoc=next(d for d in docs if d['number']=='318/2025/NĐ-CP');detail=get(path+'/'+hdoc['id'])
        t=next(t for t in detail['toc'] if t['article']=='Điều 6')
        h=get(f"{path}/{hdoc['id']}/history?record_id={t['record_id']}")
        require('future_provision_rule_not_hidden',any(e['kind']=='provision_rule' and e['date']=='2027-01-01' and not e['applicability_certified'] for e in h['events']))
    return {'transport':'production Next.js proxy','checks_passed':len(checks),'checks':checks,'comparison_samples':samples,
        'realtime':False,'legal_equivalence_verified':False,'automatic_consolidation':False}


if __name__=='__main__':
    value=check();out=ROOT/'reports/document_changes_20261030';out.mkdir(parents=True,exist_ok=True)
    (out/'deployed_verification.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in value.items() if k not in {'checks','comparison_samples'}}))
