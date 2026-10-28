"""Import the pinned, reviewed article structure of priority-three official sources."""
import json
from hashlib import sha256
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.prepare_legal_update_sources import articles_from_lines
from scripts.import_official_laws import docx_lines, pdf_lines
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={'tax_management':53,'personal_data_decree':42,'business_registration':124,
          'business_registration_amendment':22,'business_law_amendment':3,'corporate_income_tax':20,
          'corporate_income_tax_decree':26,'corporate_income_tax_circular':10,
          'corporate_income_tax_amendment':5,'vat_consolidated':18,'vat_decree_consolidated':40}

def build(catalog=None,cache=None,output=None,expected=None,parser=articles_from_lines,pdf_extractor=pdf_lines):
    catalog=Path(catalog or ROOT/'official/legal_update_sources.json')
    cache=Path(cache or ROOT/'data/official/priority3')
    sources=json.loads(catalog.read_text(encoding='utf-8'))
    expected=expected or EXPECTED
    records=[];reports=[]
    if {s['key'] for s in sources}!=set(expected):raise ValueError('Unexpected source catalog')
    for source in sources:
        lines=[]
        for item in source['files']:
            file=cache/f"{source['key']}-part{item['part']}.{item['format']}"
            data=file.read_bytes()
            if sha256(data).hexdigest()!=item['sha256']:raise ValueError('Source file drift')
            extract=docx_lines(data) if item['format']=='docx' else pdf_extractor(data)
            lines.extend((text,item['part']*100000+position) for text,position in extract)
        articles=parser(lines)
        if len(articles)!=expected[source['key']]:raise ValueError(f"Article count mismatch: {source['key']}")
        if source['articles']!=len(articles) or source['last_article']!=articles[-1]['number']:
            raise ValueError('Catalog article count or final article is inconsistent with source')
        if not any('hiệu lực' in a['title'].lower() or 'thi hành' in a['title'].lower() for a in articles[-4:]):
            raise ValueError('End-of-document provision missing')
        digest=sha256(json.dumps(source['files'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        for article in articles:
            content='\n'.join(article['parts'])
            records.append({'id':sha256(f"official-update|{source['number']}|{source['publication_date']}|{article['number']}|{content}".encode()).hexdigest()[:32],
                'source':'official_gazette_law','doc_type':'law','law_id':source['number'],'law_name':source['name'],
                'article':'Điều '+article['number'],'article_title':article['title'],'content':content,
                'author':source['author'],'source_url':source['source_url'],
                'metadata':{'topic_number':source['topic_number'],'subject_title_vi':source['name'],
                    'enterprise_domain':source['enterprise_domain'],'source_kind':'official_publication',
                    'publication_number':source['number'],'publication_date':source['publication_date'],
                    'publication_scope':'as_published_not_automatically_current',
                    'extraction_scope':'main_body_articles_without_footnotes_or_annexes',
                    'source_file_sha256':digest,'source_files':source['files'],
                    'source_position_unit':'part_times_100000_plus_'+source['position_unit'],
                    'source_position_start':article['start'],'source_position_end':article['end'],
                    'retrieved_at':source['retrieved_at'],'extraction_review':'sequential_article_count_and_boundary_checked_not_full_legal_review'}})
        reports.append({**source,'sha256':digest})
    if len({r['id'] for r in records})!=len(records):raise ValueError('Duplicate ID')
    target=Path(output or ROOT/'official/legal_updates_20261027.jsonl')
    data=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records).encode()
    target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'schema_version':1,'sources':reports,
        'records':len(records),'records_sha256':sha256(data).hexdigest(),'legal_validity_verified':False,
        'note':'Published main-body text; annexes and footnotes excluded. Amendments are separate documents, never silently merged.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'documents':len(sources),'articles':len(records),'sha256':sha256(data).hexdigest()}))

if __name__=='__main__':build()
