"""Bind conservative change-note claims to pinned XML reference paragraphs, offline."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.build_official_supplements import footnotes
from scripts.import_official_laws import docx_lines
from vietlegal.editions import mark_superseded_extractions
from vietlegal.official import read_official_laws
from vietlegal.provision_annotations import digest,parse_claim,load_annotations
ROOT=Path(__file__).resolve().parents[1]
ARTIFACTS=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')


def build(output=None):
    target=Path(output or ROOT/'official/provision_annotations_20261030.json')
    if target.exists():raise FileExistsError('Never overwrite a pinned annotation release')
    records=mark_superseded_extractions(sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in ARTIFACTS),[]))
    notes=read_official_laws(ROOT/'official/supplements_20261028.jsonl');known={r['id']:r for r in records}
    cached={sha256(p.read_bytes()).hexdigest():p for p in (ROOT/'data/official').rglob('*.docx')}
    xml={};annotations=[];skipped=Counter();scanned=0
    for note in notes:
        m=note['metadata']
        if m.get('content_kind')!='editorial_note' or not m.get('parent_article_ids'):continue
        scanned+=1;claim=parse_claim(note['content'])
        if not claim:skipped['unsupported_or_multiple_claims']+=1;continue
        file_hash=m['original_file_sha256'];file=cached.get(file_hash)
        if not file:raise FileNotFoundError('Pinned DOCX missing: '+file_hash)
        if file_hash not in xml:
            raw=file.read_bytes();xml[file_hash]=(dict((pos,text) for text,pos in docx_lines(raw)),{n['id']:n for n in footnotes(raw)})
        lines,footnote_index=xml[file_hash];original=footnote_index.get(m['footnote_id'])
        if not original or original['content']!=note['content'] or original['references']!=m['reference_paragraphs']:
            raise ValueError('Supplement does not match original XML')
        mapped=0
        for rid in m['parent_article_ids']:
            row=known.get(rid)
            if not row or row.get('metadata',{}).get('retrieval_status')=='superseded_extraction':continue
            metadata=row['metadata'];scaled=metadata['source_position_unit'].startswith('part_times_100000')
            for position in m['reference_paragraphs']:
                absolute=position+(m['original_file_part']*100000 if scaled else 0)
                if not metadata['source_position_start']<=absolute<=metadata['source_position_end']:continue
                # Same normalization as the pinned article importer. Match a whole
                # source line uniquely; never use fuzzy matching or infer a scope.
                source=re.sub(r'[ \t]+',' ',lines[position]).strip()
                matches=[];offset=0
                for line in row['content'].splitlines(keepends=True):
                    text=line.rstrip('\r\n')
                    if text==source:matches.append((offset,offset+len(text)))
                    offset+=len(line)
                if len(matches)!=1:skipped['non_unique_or_normalized_paragraph']+=1;continue
                start,end=matches[0];identity=digest(f'{rid}|{note["id"]}|{start}|{end}')[:24]
                annotations.append({'id':identity,'record_id':rid,'publication_number':row['law_id'],
                    'publication_date':metadata['publication_date'],'content_sha256':digest(row['content']),
                    'start':start,'end':end,'anchor':source,'source_paragraph':position,'file_sha256':file_hash,
                    'attachment_scope':'xml_reference_paragraph_only','evidence':{'record_id':note['id'],'content_sha256':digest(note['content'])},**claim})
                mapped+=1
        if not mapped:skipped['note_without_safe_attachment']+=1
    annotations.sort(key=lambda a:(a['record_id'],a['start'],a['id']))
    value={'schema_version':1,'as_of':'2026-10-30','review_level':'pinned_publication_editorial_note_not_independent_legal_review',
        'scope':'exact_XML_reference_paragraphs_of_supported_single_claim_notes_not_exhaustive_legal_history',
        'annotations':annotations,'audit':{'parented_notes_scanned':scanned,'skipped':dict(skipped),
        'actions':dict(Counter(a['action'] for a in annotations)),'publications':len({(a['publication_number'],a['publication_date']) for a in annotations}),
        'annotated_records':len({a['record_id'] for a in annotations}),'original_docx_files_checked':len(xml)}}
    raw=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode();target.write_bytes(raw)
    target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(raw).hexdigest(),'annotations':len(annotations)},indent=2)+'\n',encoding='utf-8')
    load_annotations(target,records,notes)
    print(json.dumps({'annotations':len(annotations),**value['audit']},ensure_ascii=False))
    return value


if __name__=='__main__':build()
