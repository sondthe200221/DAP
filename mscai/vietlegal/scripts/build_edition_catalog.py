"""Bind dated editions and preamble component claims to every pinned official file."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unicodedata
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.build_official_supplements import ARTIFACTS,footnotes
from scripts.import_official_laws import docx_lines
from scripts.import_guidance import layout_pdf_lines
ROOT=Path(__file__).resolve().parents[1]
NUMBER=re.compile(r'\b\d{1,4}/\d{4}/[\wĐđ-]+')
DATE=re.compile(r'ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})',re.I)

def parse_date(match):
    try:return date(int(match[3]),int(match[2]),int(match[1])).isoformat()
    except ValueError:return None

def component_claims(preface):
    chunks=re.split(r'(?im)(?=^(?:\d+[.)]\s*)?(?:luật|bộ luật|pháp lệnh|nghị quyết|nghị định|thông tư|quyết định)\b)',preface)
    result=[]
    for chunk in chunks:
        effect=re.search(r'có hiệu lực(?: thi hành)?(?: kể)?\s+từ\s+',chunk,re.I)
        number=NUMBER.search(chunk)
        when=DATE.search(chunk,effect.end()) if effect else None
        if not (number and when and parse_date(when)):continue
        result.append({'number':number[0],'effective_from':parse_date(when),
                       'anchor':chunk[:when.end()].strip()})
    return result

def build():
    target=ROOT/'official/edition_catalog_20261028.json'
    if target.exists():raise FileExistsError('Edition catalog already pinned')
    cache={sha256(p.read_bytes()).hexdigest():p for p in (ROOT/'data/official').rglob('*') if p.suffix in {'.docx','.pdf'}}
    editions=[]
    for name in ARTIFACTS:
        m=json.loads((ROOT/f'official/{name}.manifest.json').read_text(encoding='utf-8'))
        for s in m['sources']:
            item=(s.get('files') or [{'sha256':s['sha256'],'format':s['format'],'part':1}])[0]
            data=cache[item['sha256']].read_bytes()
            lines=docx_lines(data) if item['format']=='docx' else layout_pdf_lines(data)
            first=next((i for i,(t,_) in enumerate(lines) if re.match(r'^Điều\s*1\s*\.',unicodedata.normalize('NFC',t).strip())),None)
            if first is None:raise ValueError('Cannot bind preface: '+s['number'])
            preface='\n'.join(t for t,_ in lines[:first]);canonical=unicodedata.normalize('NFC',preface)
            header=re.search(r'Hà\s+Nội,?\s+('+DATE.pattern+r')',canonical,re.I)
            header_date=parse_date(DATE.search(header[0])) if header else None
            published=s.get('publication_date') or s.get('date')
            components=component_claims(canonical) if 'VBHN' in s['number'] else []
            if header_date and header_date!=published:raise ValueError('Header date differs: '+s['number'])
            editions.append({'number':s['number'],'publication_date':published,'source_url':s['source_url'],
                'file_sha256':item['sha256'],'file_format':item['format'],'preface':preface,
                'preface_sha256':sha256(preface.encode()).hexdigest(),'header_date':header_date,
                'header_date_status':'matches_pinned_catalog' if header_date else 'not_extracted',
                'components':components,'family_id':components[0]['number'] if components else s['number'],
                'review_scope':'pinned_file_preamble_claims_not_full_current_validity',
                'current_validity':'not_fully_verified'})
            print(s['number'],'components',len(components),'header',header_date,flush=True)
    data=(json.dumps({'as_of':'2026-10-28','editions':editions},ensure_ascii=False,indent=2)+'\n').encode()
    target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),'editions':len(editions)},indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':build()
