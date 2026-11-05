"""Verify edition/preamble/page evidence and retain old extraction records for audit."""
from hashlib import sha256
import json
from .db_assets import asset_path as Path
import re
import unicodedata
from datetime import date

def read_editions(path,audit_path,records):
    path=Path(path);data=path.read_bytes();manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    value=json.loads(data)
    if sha256(data).hexdigest()!=manifest['sha256'] or len(value['editions'])!=manifest['editions']:raise ValueError('Edition catalog mismatch')
    audit_path=Path(audit_path);raw=audit_path.read_bytes();audit_manifest=json.loads(audit_path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    pages=json.loads(raw)['publications']
    if sha256(raw).hexdigest()!=audit_manifest['sha256'] or len(pages)!=audit_manifest['publications']:raise ValueError('Publication page audit mismatch')
    checked={(p['number'],p['publication_date'],p['source_url']) for p in pages if p['number_in_title'] and p['date_matches']
             and p['number'] in p['page_title'] and p['page_issued_date']==p['publication_date']}
    pinned=set()
    for r in records:
        m=r.get('metadata',{})
        if r.get('source')!='official_gazette_law':continue
        files=m.get('source_files') or [{'sha256':m.get('source_file_sha256')}]
        pinned.update((r['law_id'],m.get('publication_date'),r.get('source_url'),f.get('sha256')) for f in files)
    seen=set()
    for e in value['editions']:
        key=(e['number'],e['publication_date'],e['source_url'])
        if key in seen or key not in checked or (*key,e['file_sha256']) not in pinned:raise ValueError('Unbound or duplicate edition identity')
        seen.add(key)
        if sha256(e['preface'].encode()).hexdigest()!=e['preface_sha256']:raise ValueError('Edition preface drift')
        for c in e['components']:
            if c['anchor'] not in unicodedata.normalize('NFC',e['preface']):raise ValueError('Edition component anchor mismatch')
            when=date.fromisoformat(c['effective_from'])
            dates=re.findall(r'(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})',c['anchor'])
            if c['number'] not in c['anchor'] or not dates or tuple(map(int,dates[-1]))!=(when.day,when.month,when.year):
                raise ValueError('Edition component date/identity mismatch')
    expected={(r['law_id'],r.get('metadata',{}).get('publication_date'),r['source_url']) for r in records if r.get('source')=='official_gazette_law'}
    if seen!=expected:raise ValueError('Official publication missing from edition review')
    return value

def annotate_editions(records,catalog):
    by={(e['number'],e['publication_date'],e['source_url']):e for e in catalog['editions']}
    result=[]
    for row in records:
        m=row.get('metadata',{});e=by.get((row.get('law_id'),m.get('publication_date'),row.get('source_url')))
        if e:
            info={k:e[k] for k in ('family_id','publication_date','components','preface_sha256','file_sha256','review_scope')}
            info['component_date_parse_complete']=len(re.findall('có hiệu lực',unicodedata.normalize('NFC',e['preface']),re.I))<=len(e['components'])
            row={**row,'metadata':{**m,'edition_info':info}}
        result.append(row)
    return result

def mark_superseded_extractions(records):
    by={r['id']:r for r in records};replaced={}
    for row in records:
        correction=row.get('metadata',{}).get('source_correction')
        if not correction:continue
        old=by.get(correction['supersedes_record_id'])
        if (not old or old['law_id']!=row['law_id'] or old['source_url']!=row['source_url']
                or sha256(old['content'].encode()).hexdigest()!=correction['original_content_sha256']
                or not old['content'].startswith(row['content'])):raise ValueError('Unsafe extraction correction')
        if old['id'] in replaced:raise ValueError('Ambiguous extraction correction')
        replaced[old['id']]=row['id']
    return [{**r,'metadata':{**r.get('metadata',{}),'retrieval_status':'superseded_extraction',
            'corrected_record_id':replaced[r['id']]}} if r['id'] in replaced else r for r in records]
