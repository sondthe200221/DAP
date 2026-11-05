"""Pinned DOCX footnote instructions attached to exact source paragraphs.

These are publication editorial claims, never independent applicability decisions.
"""
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
from .db_assets import asset_path as Path
import re

CLAIM=re.compile(r'^(?:(Điều|Khoản|Điểm) này được (sửa đổi, bổ sung|sửa đổi|bổ sung|bãi bỏ)|Cụm từ [“\"].+?[”\"] được (thay thế|thay|bãi bỏ))')
DATE=re.compile(r'có hiệu lực(?: thi hành)?(?: kể từ)? (?:ngày )?(\d{1,2}) tháng (\d{1,2}) năm (\d{4})',re.I)
NUMBER=re.compile(r'\b\d{1,4}/\d{4}/[\wĐđ-]+')
ACTIONS={'sửa đổi, bổ sung':'amended','sửa đổi':'amended','bổ sung':'added','bãi bỏ':'repealed','thay thế':'phrase_replaced','thay':'phrase_replaced'}


def parse_claim(text):
    """Only a single explicit, scoped claim; uncertain/multiple claims stay unlabelled."""
    text=text.strip();match=CLAIM.match(text)
    if not match or text.count('theo quy định tại')!=1:return None
    dates=list(DATE.finditer(text))
    if len(dates)!=1:return None
    try:when=date(int(dates[0][3]),int(dates[0][2]),int(dates[0][1])).isoformat()
    except ValueError:return None
    citation=text.split('theo quy định tại',1)[1].split(', có hiệu lực',1)[0].strip()
    numbers=list(NUMBER.finditer(citation))
    if len(numbers)!=1:return None
    article=re.search(r'\bĐiều\s+(\d+[a-zđ]?)(?=\s|[.,]|$)',citation)
    if not article:return None
    return {'action':ACTIONS[match[2] or match[3]],'action_label':(match[2] or match[3]).capitalize(),'claimed_scope':match[1] or 'Cụm từ',
            'effective_from':when,'amending_number':numbers[0][0],'amending_article':'Điều '+article[1],
            'citation':citation}


def digest(text):return sha256(text.encode()).hexdigest()


def load_annotations(path,records,notes):
    """Reject the entire catalog on drift; never display a partially trusted mapping."""
    path=Path(path);raw=path.read_bytes();manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    value=json.loads(raw);known={r['id']:r for r in records};proofs={r['id']:r for r in notes}
    if digest(raw.decode())!=manifest['sha256'] or len(value['annotations'])!=manifest['annotations']:
        raise ValueError('Provision annotation catalog mismatch')
    if value.get('schema_version')!=1 or value.get('review_level')!='pinned_publication_editorial_note_not_independent_legal_review':
        raise ValueError('Unsupported annotation review scope')
    result=defaultdict(list);seen=set();cited_index=defaultdict(list)
    for row in records:
        if row.get('source')=='official_gazette_law' and row.get('metadata',{}).get('retrieval_status')!='superseded_extraction':
            cited_index[(row.get('law_id'),row.get('article'))].append(row)
    for a in value['annotations']:
        row=known.get(a['record_id']);proof=proofs.get(a['evidence']['record_id'])
        if not row or not proof:raise ValueError('Missing annotation target or footnote')
        m=row.get('metadata',{});p=proof.get('metadata',{});start=a['start'];end=a['end'];claimed=parse_claim(proof['content'])
        files=m.get('source_files') or [{'sha256':m.get('source_file_sha256')}]
        position=a['source_paragraph']+(p['original_file_part']*100000 if m.get('source_position_unit','').startswith('part_times_100000') else 0)
        if (row.get('source')!='official_gazette_law' or m.get('retrieval_status')=='superseded_extraction'
            or proof.get('source')!='official_gazette_law' or p.get('content_kind')!='editorial_note'
            or row['law_id']!=a['publication_number'] or m.get('publication_date')!=a['publication_date']
            or row['law_id']!=proof['law_id'] or m.get('publication_date')!=p.get('publication_date')
            or row['source_url']!=proof['source_url'] or a['record_id'] not in p.get('parent_article_ids',[])
            or a['source_paragraph'] not in p.get('reference_paragraphs',[])
            or not m['source_position_start']<=position<=m['source_position_end']
            or a['file_sha256']!=p.get('original_file_sha256') or a['file_sha256'] not in {f.get('sha256') for f in files}
            or a['content_sha256']!=digest(row['content']) or a['evidence']['content_sha256']!=digest(proof['content'])
            or not isinstance(start,int) or not isinstance(end,int) or not 0<=start<end<=len(row['content'])
            or row['content'][start:end]!=a['anchor'] or start and row['content'][start-1]!='\n'
            or end<len(row['content']) and row['content'][end] not in '\r\n'
            or a.get('attachment_scope')!='xml_reference_paragraph_only'
            or a['id']!=digest(f'{row["id"]}|{proof["id"]}|{start}|{end}')[:24]
            or claimed is None or any(a.get(k)!=v for k,v in claimed.items())):
            raise ValueError('Provision annotation evidence or target drift')
        key=(row['id'],proof['id'],start,end)
        if key in seen:raise ValueError('Duplicate provision annotation')
        seen.add(key)
        # Resolve only an unambiguous official article of the cited instrument.
        cited=cited_index[(a['amending_number'],a['amending_article'])]
        result[row['id']].append({**a,'evidence':{**a['evidence'],'text':proof['content'],'source_url':proof['source_url'],
            'footnote_label':proof['article'],'footnote_id':p['footnote_id']},
            'amending_record_id':cited[0]['id'] if len(cited)==1 else None,
            'review_level':value['review_level'],'applicability_certified':False})
    return dict(result)
