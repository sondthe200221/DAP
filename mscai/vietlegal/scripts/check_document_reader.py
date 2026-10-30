"""Verify reader endpoints through the production UI proxy against pinned articles."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]

def check(base='http://127.0.0.1:5273/backend-api'):
    checks=[]
    def require(name,ok):
        checks.append({'check':name,'passed':bool(ok)})
        if not ok:raise ValueError('Reader acceptance failed: '+name)
    rows=sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in (
        'enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')),[])
    by={r['id']:r for r in rows}
    with httpx.Client(base_url=base,trust_env=False,timeout=180) as c:
        def get(path):
            r=c.get(path);r.raise_for_status();return r.json()
        official=get('/api/v1/legal/documents?source=official_gazette_law&limit=50')
        require('39_scoped_publications',official['total']==39 and len(official['results'])==39)
        require('3042_active_articles',sum(d['section_count'] for d in official['results'])==3042)
        for item in official['results']:
            doc=get('/api/v1/legal/documents/'+item['id'])
            require('toc_identity_'+item['id'],len(doc['toc'])==item['section_count'] and doc['completeness']=='not_certified')
            for t in [doc['toc'][0],doc['toc'][-1]]:
                s=get(f"/api/v1/legal/documents/{doc['id']}/sections/{t['record_id']}")
                require('source_bytes_'+t['record_id'],s['content']==by[t['record_id']]['content'] and s['content_sha256']==sha256(s['content'].encode()).hexdigest())
                require('permalink_'+t['record_id'],get('/api/v1/legal/documents/by-record/'+t['record_id'])['document_id']==doc['id'])
        fixed=get('/api/v1/legal/documents/by-record/0081d9579be635089f87012347b369da')
        require('retired_extraction_resolves_corrected',fixed['record_id']=='429ade636ee008528c206820096e5437' and bool(fixed['corrected_from']))
        require('nonexistent_record_404',c.get('/api/v1/legal/documents/by-record/no-such-record').status_code==404)
        require('invalid_pagination_422',c.get('/api/v1/legal/documents?offset=-1').status_code==422)
        require('unknown_type_422',c.get('/api/v1/legal/documents?doc_type=bad').status_code==422)
        precedent=get('/api/v1/legal/documents/by-record/official-precedent-44-2021-al')
        section=get(f"/api/v1/legal/documents/{precedent['document_id']}/sections/{precedent['record_id']}")
        require('precedent_is_excerpt',section['metadata']['content_scope']=='published_precedent_excerpt_only')
        first=get('/api/v1/legal/documents?limit=1');second=get('/api/v1/legal/documents?limit=1&offset=1')
        require('pagination_stable_and_distinct',first['total']==second['total'] and first['results'][0]['id']!=second['results'][0]['id'])
    return {'transport':'production Next.js proxy','checks':checks,'checks_passed':len(checks),
        'source_publications':39,'active_articles':3042,'catalog_groups':first['total'],
        'legal_completeness_certified':False,'model_required_for_reader':False}

if __name__=='__main__':
    value=check();out=ROOT/'reports/reader_20261030';out.mkdir(parents=True,exist_ok=True)
    (out/'deployed_verification.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in value.items() if k!='checks'}))
