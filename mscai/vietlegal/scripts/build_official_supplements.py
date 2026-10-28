"""Extract annex/form sections and DOCX editorial footnotes from every pinned original."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
from scripts.import_official_laws import docx_lines
from scripts.import_guidance import layout_pdf_lines
ROOT=Path(__file__).resolve().parents[1]
ARTIFACTS=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028')
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
W='{'+NS['w']+'}'

def heading(text):
    text=unicodedata.normalize('NFC',text).strip()
    return bool(re.match(r'^(?:PHỤ LỤC|Phụ lục|Mẫu số|MẪU SỐ)(?:\s|:|$)',text))

def sections(lines,last_body_position):
    """Only headings after main-body end; references inside articles are not annexes."""
    result=[];current=None
    for text,pos in lines:
        if pos<=last_body_position:continue
        if heading(text):
            if current:result.append(current)
            current={'title':text.strip(),'parts':[],'start':pos,'end':pos}
        if current and text.strip():current['parts'].append(text.strip());current['end']=pos
    if current:result.append(current)
    return result

def footnotes(data):
    with ZipFile(BytesIO(data)) as z:
        if 'word/footnotes.xml' not in z.namelist():return []
        document=ET.fromstring(z.read('word/document.xml'))
        refs={}
        for pos,p in enumerate(document.findall('.//w:body//w:p',NS),1):
            for ref in p.findall('.//w:footnoteReference',NS):refs.setdefault(ref.attrib.get(W+'id'),[]).append(pos)
        result=[]
        for node in ET.fromstring(z.read('word/footnotes.xml')).findall('w:footnote',NS):
            identity=node.attrib.get(W+'id')
            if node.attrib.get(W+'type') or not identity or int(identity)<=0:continue
            paragraphs=[''.join(t.text or '' for t in p.findall('.//w:t',NS)) for p in node.findall('.//w:p',NS)]
            text='\n'.join(p for p in paragraphs if p.strip())
            if text:result.append({'id':identity,'content':text,'references':refs.get(identity,[])})
        return result

def build(output=None):
    target=Path(output or ROOT/'official/supplements_20261028.jsonl')
    if target.exists():raise FileExistsError('Choose a new artifact; never overwrite a pinned supplement release')
    cached={sha256(p.read_bytes()).hexdigest():p for p in (ROOT/'data/official').rglob('*') if p.suffix in {'.pdf','.docx'}}
    reports=[];records=[];inventory=[];corrections=[]
    for name in ARTIFACTS:
        manifest=json.loads((ROOT/f'official/{name}.manifest.json').read_text(encoding='utf-8'))
        articles=read_official_laws(ROOT/f'official/{name}.jsonl')
        for s in manifest['sources']:
            rows=[r for r in articles if r['law_id']==s['number']]
            if not rows:raise ValueError('Missing parent articles')
            date=rows[0]['metadata']['publication_date'];source_url=s['source_url']
            files=s.get('files') or [{'url':s['download_url'],'sha256':s['sha256'],'format':s['format'],'part':1}]
            counts=Counter();formats=[]
            def add(kind,label,content,item,start,end,extra=None):
                nonlocal records
                key=f"official-supplement|{s['number']}|{date}|{item['sha256']}|{kind}|{start}|{label}|{content}"
                meta={**rows[0]['metadata'],'content_kind':kind,'parent_publication':s['number'],
                    'source_files':files,'source_file_sha256':s['sha256'],
                    'source_position_start':start,'source_position_end':end,
                    'extraction_scope':'supplement_text_not_fillable_layout_or_independent_legal_rule',
                    'original_file_sha256':item['sha256'],'original_file_part':item['part'],
                    **(extra or {})}
                records.append({'id':sha256(key.encode()).hexdigest()[:32],'source':'official_gazette_law','doc_type':'law',
                    'law_id':s['number'],'law_name':rows[0]['law_name'],'article':label,'article_title':label,
                    'author':rows[0]['author'],'content':content,'source_url':source_url,'metadata':meta})
                counts[kind]+=1
            for item in files:
                path=cached.get(item['sha256'])
                if path is None:raise FileNotFoundError('Pinned original missing: '+s['number'])
                data=path.read_bytes();is_docx=item['format']=='docx';part=item['part'];formats.append(item['format'])
                lines=docx_lines(data) if is_docx else layout_pdf_lines(data)
                # Original first batch uses unscaled paragraph positions; later
                # batches encode part*100000+position. Convert each explicitly.
                last=max(rows,key=lambda r:r['metadata']['source_position_start'])
                end=last['metadata']['source_position_start']
                if end>=100000:
                    boundary=end-part*100000-1
                    if boundary>=100000:continue
                else:boundary=end-1 if part==1 else 0
                for seq,section in enumerate(sections(lines,boundary),1):
                    kind='form' if re.match(r'^mẫu\s+số',unicodedata.normalize('NFC',section['title']),re.I) else 'annex'
                    if kind=='form' and len(section['parts'])<4:kind='attachment_index_entry'
                    label=f"{section['title'][:220]} · phần {part}, mục {seq}"
                    add(kind,label,'\n'.join(section['parts']),item,section['start'],section['end'],
                        {'source_position_unit':'paragraph' if is_docx else 'page','table_structure_preserved':False})
                # Audit previously imported last articles independently: older
                # releases can contain annexes attached to the final article.
                for row in rows:
                    parts=row['content'].splitlines()
                    cuts=[i for i,line in enumerate(parts) if heading(line)]
                    if not cuts or any(c['metadata']['source_correction']['supersedes_record_id']==row['id'] for c in corrections):continue
                    cut=cuts[0]
                    if cut==0:raise ValueError('Article unexpectedly starts with annex')
                    for i,line in enumerate(parts[:cut]):
                        if line.strip() in {'Nơi nhận:','TM. CHÍNH PHỦ','KT. BỘ TRƯỞNG','BỘ TRƯỞNG'}:cut=i;break
                    content='\n'.join(parts[:cut]).rstrip()
                    if len(content)<40:raise ValueError('Unsafe article correction boundary')
                    normalize=lambda value:re.sub(r'\s+',' ',value).strip()
                    offset=part*100000 if end>=100000 else 0
                    matches=[pos for text,pos in lines if normalize(text)==normalize(parts[cut-1])
                             and row['metadata']['source_position_start']<=pos+offset<=row['metadata']['source_position_end']]
                    if not matches:raise ValueError('Cannot bind corrected article end to original paragraph')
                    corrected_end=matches[-1]+offset
                    corrected={**row,'id':sha256(('corrected-main-body|'+row['id']+'|'+content).encode()).hexdigest()[:32],
                        'content':content,'metadata':{**row['metadata'],
                            'source_position_end':corrected_end,
                            'extraction_scope':'corrected_main_body_annexes_separately_indexed',
                            'source_correction':{'supersedes_record_id':row['id'],
                                'original_content_sha256':sha256(row['content'].encode()).hexdigest(),
                                'reason':'annex_or_form_text_was_attached_to_last_article',
                                'preserved_original_prefix_lines':cut}}}
                    corrections.append(corrected)
                if is_docx:
                    for note in footnotes(data):
                        canonical={r['metadata']['source_correction']['supersedes_record_id']:r for r in corrections}
                        parent_rows=[canonical.get(r['id'],r) for r in rows]
                        parents=[r['id'] for r in parent_rows if any(
                            r['metadata']['source_position_start']<= (part*100000+pos if end>=100000 else pos)<=r['metadata']['source_position_end']
                            for pos in note['references'])]
                        add('editorial_note',f"Chú thích DOCX {note['id']} · phần {part}",note['content'],item,0,0,
                            {'source_position_unit':'docx_footnote_id','footnote_id':note['id'],
                             'reference_paragraphs':note['references'],'parent_article_ids':parents})
            reports.append({**s,'sha256':s['sha256']})
            inventory.append({'number':s['number'],'publication_date':date,'source_url':source_url,
                'files':files,'counts':dict(counts),'all_pinned_files_read':True,
                'docx_footnote_scope':'xml_footnotes_read' if 'docx' in formats else 'pdf_notes_inline_not_separately_identified',
                'annex_scope':'explicit_headings_after_article_body','original_layout_in_text':False})
            print(s['number'],dict(counts),flush=True)
    if len({r['id'] for r in records})!=len(records):raise ValueError('Duplicate supplement ID')
    data=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records).encode();target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'schema_version':1,'records':len(records),
        'records_sha256':sha256(data).hexdigest(),'sources':reports,'publications':inventory,
        'counts':dict(Counter(r['metadata']['content_kind'] for r in records)),
        'legal_validity_verified':False,'note':'Supplement excerpts and editorial notes; original files retain authoritative layout. No automatic applicability certification.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('TOTAL',len(records))
    correction_path=target.with_name('article_corrections_20261028.jsonl')
    if correction_path.exists():raise FileExistsError('Correction release already exists')
    corrected_data=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in corrections).encode()
    correction_path.write_bytes(corrected_data)
    correction_path.with_suffix('.manifest.json').write_text(json.dumps({'records':len(corrections),
        'records_sha256':sha256(corrected_data).hexdigest(),'sources':reports,
        'legal_validity_verified':False,'corrections':[r['metadata']['source_correction'] for r in corrections]},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('CORRECTED',[(r['law_id'],r['article']) for r in corrections])

if __name__=='__main__':build()
