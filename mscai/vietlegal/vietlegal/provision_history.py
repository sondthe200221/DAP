"""Record-level claims from the original Phapdien source note, never legal certification."""
from datetime import datetime
from hashlib import sha256
import re
from .domains import fold

EFFECT=re.compile(r'có hiệu lực(?:\s+thi hành)?(?:\s+kể từ)?\s+ngày\s+(\d{1,2}/\d{1,2}/\d{4})',re.I)
NUMBER=re.compile(r'\b\d{1,4}/\d{4}/[\wĐđ-]+')

def parse_history(row):
    if row.get('source')!='phapdien' or row.get('doc_type')!='law':return None
    note=row.get('metadata',{}).get('source_note_text') or ''
    if not note:return None
    numbers=list(NUMBER.finditer(note));dates=[]
    for m in EFFECT.finditer(note):
        try:when=datetime.strptime(m[1],'%d/%m/%Y').date().isoformat()
        except ValueError:continue
        if when<'1901-01-01':continue
        preceding=[n for n in numbers if n.end()<=m.start()]
        if not preceding:continue
        n=preceding[-1]
        dates.append({'number':n[0],'date':when,'anchor':note[n.start():m.end()],
                      'start':n.start(),'end':m.end()})
    first=numbers[0][0] if numbers else None
    primary=next((d for d in dates if d['number']==row.get('law_id')),None) if first==row.get('law_id') else None
    changed=bool(re.search(r'sua doi|bo sung|bai bo|thay the',fold(note)))
    changes=[d for d in dates if d is not primary and d['number']!=row.get('law_id')
             and primary and re.search(r'sua doi|bo sung|bai bo|thay the',fold(note[primary['end']:d['start']]))]
    return {'schema_version':1,'review_level':'original_source_note_only_not_independently_crosschecked',
            'source_url':row.get('source_url'),'note_sha256':sha256(note.encode()).hexdigest(),
            'content_sha256':sha256(row['content'].encode()).hexdigest(),
            'primary_date_claim':primary,'change_date_claims':changes,
            'has_change_wording':changed,
            'historical_text_reconstructed':False}

def annotate_histories(rows):
    result=[];stats={'source_notes':0,'primary_date_claims':0,'notes_with_change_dates':0,
                     'notes_with_change_wording':0,'independently_verified':0}
    for row in rows:
        h=parse_history(row)
        if h:
            stats['source_notes']+=1
            stats['primary_date_claims']+=bool(h['primary_date_claim'])
            stats['notes_with_change_dates']+=bool(h['change_date_claims'])
            stats['notes_with_change_wording']+=h['has_change_wording']
            row={**row,'metadata':{**row.get('metadata',{}),'provision_history':h}}
        result.append(row)
    return result,stats
