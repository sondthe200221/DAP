"""Verify scoped MIX composition, chronology and provenance through production proxy."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.build_mix_catalog import NAMES
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]


def check(base='http://127.0.0.1:5273/backend-api'):
    checks=0;samples=[]
    def require(name,ok):
        nonlocal checks
        if not ok:raise ValueError('MIX acceptance: '+name)
        checks+=1
    rows=sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in NAMES),[]);by={r['id']:r for r in rows}
    catalog=json.loads((ROOT/'official/controlled_mix_20261030.json').read_text(encoding='utf-8'))
    entries={e['base']['record_id']:e for e in catalog['entries']}
    with httpx.Client(base_url=base,trust_env=False,timeout=180) as c:
        path='/api/v1/legal'
        def get(url,**kwargs):r=c.get(url,**kwargs);r.raise_for_status();return r.json()
        scopes=get(path+'/mix/scopes')
        require('4_scopes_5_operations',len(scopes['scopes'])==4 and sum(s['operations'] for s in scopes['scopes'])==5)
        for scope in scopes['scopes']:
            ref=scope['reference'];rid=ref['record_id'];doc=ref['document_id'];entry=entries[rid];original=by[rid]
            url=f'{path}/documents/{doc}/mix'
            def mix(day,procedure='unknown'):return get(url,params={'record_id':rid,'as_of':day,'procedure':procedure})
            old=mix('2026-07-22');unknown=mix('2026-07-23');new=mix('2026-07-23','received_since_amendment')
            pending=mix('2026-07-23','pending_before_regular');exception=mix('2026-07-23','pending_before_dissolution_or_suspension')
            require('base_'+rid,old['status']=='base_draft' and old['content']==original['content'])
            require('missing_transition_context_'+rid,unknown['status']=='needs_transition_context' and unknown['content'] is None)
            require('mixed_hash_'+rid,new['content_sha256']==entry['result_sha256']==sha256(new['content'].encode()).hexdigest())
            require('transition_old_'+rid,pending['status']=='transitional_base_draft' and pending['content']==old['content'])
            require('transition_exception_'+rid,exception['content']==new['content'])
            require('all_changes_audited_'+rid,len(new['changes'])==len(entry['operations']) and all(x['applied'] for x in new['changes']))
            require('not_legal_certification_'+rid,not new['applicability_certified'] and not new['complete_legal_history_verified'])
            require('exact_composition_'+rid,''.join(s['text'] for s in new['segments'])==new['content'])
            for s in new['segments']:
                if s['record_id']:
                    r=by[s['record_id']]
                    require('segment_origin_'+rid,s['text']==r['content'][s['source_start']:s['source_end']] and s['source_sha256']==sha256(r['content'].encode()).hexdigest() and s['reference']['record_id']==r['id'])
                else:require('separator_not_legal_text_'+rid,s['kind']=='separator' and s['text']=='\n')
            for change in new['changes']:
                p=change['evidence'];r=by[p['record_id']]
                require('directive_proof_'+change['id'],p['anchor'] in r['content'] and p['content_sha256']==sha256(r['content'].encode()).hexdigest())
            for day,state in [('2025-06-30','before_base_effective'),('2026-10-29','beyond_review_cutoff')]:
                result=mix(day);require('blocked_'+rid+day,result['status']==state and result['content'] is None and result['segments']==[])
            conflict=mix('2026-07-22','received_since_amendment')
            require('conflicting_context_'+rid,conflict['status']=='case_date_conflict' and conflict['content'] is None)
            restored=mix('2026-07-22');require('no_state_mutation_'+rid,restored['content_sha256']==old['content_sha256'])
            source=get(f'{path}/documents/{doc}/sections/{rid}')
            require('stored_source_unchanged_'+rid,source['content']==original['content'])
            if scope['article']=='Điều 37':require('repeal_without_fabricated_text',new['status']=='repealed_draft' and new['content']=='' and not new['segments'])
            samples.append({'reference':ref,'article':scope['article'],'result_sha256':new['content_sha256'],'result_characters':len(new['content']),
                'before_date':'2026-07-22','after_date':'2026-07-23','procedure':'received_since_amendment','status':new['status']})
        ref=scopes['scopes'][0]['reference'];url=f"{path}/documents/{ref['document_id']}/mix"
        require('invalid_date_422',c.get(url,params={'record_id':ref['record_id'],'as_of':'2026-02-31'}).status_code==422)
        require('wrong_member_404',c.get(url,params={'record_id':'missing','as_of':'2026-07-23'}).status_code==404)
        require('invalid_procedure_422',c.get(url,params={'record_id':ref['record_id'],'as_of':'2026-07-23','procedure':'guess'}).status_code==422)
        unsupported=get(path+'/documents/by-record/e59fae2e44731173333588ac1c518f73')
        blocked=get(f"{path}/documents/{unsupported['document_id']}/mix",params={'record_id':unsupported['record_id'],'as_of':'2026-07-23','procedure':'received_since_amendment'})
        require('unsupported_does_not_infer_from_footnotes',blocked['status']=='unsupported' and blocked['content'] is None)
    return {'transport':'production Next.js proxy','checks_passed':checks,'scopes_verified':4,'operations_verified':5,
        'reviewed_through':catalog['reviewed_through'],'samples':samples,'source_text_modified':False,
        'applicability_certified':False,'complete_legal_history_verified':False,'model_required':False}


if __name__=='__main__':
    value=check();out=ROOT/'reports/controlled_mix_20261030';out.mkdir(parents=True,exist_ok=True)
    (out/'deployed_verification.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in value.items() if k!='samples'}))
