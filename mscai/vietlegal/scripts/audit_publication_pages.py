"""Cross-check every pinned source page's identity and issued date, preserving conflicts."""
from datetime import datetime
from hashlib import sha256
import html
import json
from pathlib import Path
import re
import ssl
import sys
import time
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.import_official_laws import fetch
from scripts.build_official_supplements import ARTIFACTS
ROOT=Path(__file__).resolve().parents[1]

def audit():
    target=ROOT/'official/publication_page_audit_20261028.json'
    if target.exists():raise FileExistsError('Page audit already pinned')
    cache=ROOT/'data/official/release-review-20261028';cache.mkdir(parents=True,exist_ok=True)
    results=[]
    with httpx.Client(trust_env=False,verify=ssl.create_default_context(),timeout=90,follow_redirects=False) as c:
        for name in ARTIFACTS:
            for s in json.loads((ROOT/f'official/{name}.manifest.json').read_text(encoding='utf-8'))['sources']:
                response=fetch(c,s['source_url']);raw=response.content
                plain=html.unescape(re.sub('<[^>]+>',' ',response.text));plain=re.sub(r'\s+',' ',plain)
                head=re.search(r'<h1\b[^>]*>(.*?)</h1>',response.text,re.S|re.I)
                title=html.unescape(re.sub('<[^>]+>',' ',head[1])).strip() if head else ''
                issued=re.search(r'Ban hành:\s*(\d{1,2}/\d{1,2}/\d{4})',plain)
                when=datetime.strptime(issued[1],'%d/%m/%Y').date().isoformat() if issued else None
                expected=s.get('publication_date') or s.get('date')
                result={'number':s['number'],'publication_date':expected,'source_url':s['source_url'],
                    'page_sha256':sha256(raw).hexdigest(),'page_title':title,'page_issued_date':when,
                    'number_in_title':s['number'] in title,'date_matches':when==expected,
                    'current_validity':'not_fully_verified','checked_on':'2026-10-28'}
                (cache/(sha256(s['source_url'].encode()).hexdigest()[:20]+'.html')).write_bytes(raw)
                results.append(result);print(s['number'],result['number_in_title'],result['date_matches'],flush=True)
                time.sleep(.25)
    data=(json.dumps({'as_of':'2026-10-28','publications':results},ensure_ascii=False,indent=2)+'\n').encode()
    target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),'publications':len(results)},indent=2)+'\n',encoding='utf-8')
    print('ALL MATCH',all(r['number_in_title'] and r['date_matches'] for r in results))

if __name__=='__main__':audit()
