from hashlib import sha256
import json
from .db_assets import asset_path as Path
import re
from datetime import date

def annotate_rules(records,path):
    path=Path(path);raw=path.read_bytes();m=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    rules=json.loads(raw)['rules'];by={r['id']:r for r in records}
    if sha256(raw).hexdigest()!=m['sha256'] or len(rules)!=m['rules']:raise ValueError('Provision rule artifact mismatch')
    for rule in rules:
        proof=rule['evidence'];row=by.get(proof['record_id'])
        if (not row or row['law_id']!=rule['number'] or row['source_url']!=proof['source_url']
                or row.get('source')!='official_gazette_law'
                or sha256(row['content'].encode()).hexdigest()!=proof['content_sha256'] or proof['anchor'] not in row['content']):
            raise ValueError('Provision rule evidence mismatch')
        if rule['scope'] not in {'whole_article','depends_on_person_category','clause_3_only'}:raise ValueError('Unsupported provision scope')
        if not re.search(r'Điều\s+'+re.escape(rule['article_number'])+r'\b',row['content']):raise ValueError('Provision target not named by evidence')
        if rule.get('not_before'):
            when=date.fromisoformat(rule['not_before'])
            dates=[(int(d),int(m),int(y)) for d,m,y in re.findall(r'(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})',proof['anchor'])]
            if (when.day,when.month,when.year) not in dates:raise ValueError('Provision date is not present in the evidence anchor')
    result=[]
    for row in records:
        article=re.fullmatch(r'Điều (\d+[a-zđ]?)',row.get('article',''))
        selected=[rule for rule in rules if rule['number']==row.get('law_id') and article and rule['article_number']==article[1]]
        if selected:row={**row,'metadata':{**row.get('metadata',{}),'provision_date_rules':selected}}
        result.append(row)
    return result
