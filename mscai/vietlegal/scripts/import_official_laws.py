"""Import article text from a curated official Gazette catalog; never infer legal validity."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import re
import ssl
from urllib.parse import unquote,urljoin,urlparse
import xml.etree.ElementTree as ET
from zipfile import ZipFile
import httpx

ROOT=Path(__file__).resolve().parents[1]
ALLOWED={'congbao.chinhphu.vn','vanban.chinhphu.vn','g7.cdnchinhphu.vn','congbaocdn.chinhphu.vn','congbao.cdnchinhphu.vn','datafiles.chinhphu.vn'}


class Links(HTMLParser):
    def __init__(self): super().__init__(); self.links=[]; self.active=None; self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a': self.active=dict(attrs).get('href'); self.parts=[]
    def handle_data(self,data):
        if self.active is not None: self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.active is not None:
            self.links.append((self.active,''.join(self.parts).strip())); self.active=None


def checked_url(url):
    if urlparse(url).scheme!='https' or urlparse(url).hostname not in ALLOWED:
        raise ValueError(f'Unexpected non-official URL: {url}')
    return url


def fetch(client,url):
    for _ in range(6):
        response=client.get(checked_url(url))
        if response.is_redirect:
            url=urljoin(url,response.headers['location']); continue
        response.raise_for_status(); return response
    raise ValueError('Too many redirects')


def docx_lines(data):
    namespace={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(BytesIO(data)) as archive:
        root=ET.fromstring(archive.read('word/document.xml'))
    return [(''.join(node.text or '' for node in paragraph.findall('.//w:t',namespace)),index+1)
            for index,paragraph in enumerate(root.findall('.//w:body//w:p',namespace))]


def pdf_lines(data):
    from pypdf import PdfReader
    rows=[]
    for number,page in enumerate(PdfReader(BytesIO(data)).pages,1):
        for line in (page.extract_text() or '').splitlines():
            line=line.strip()
            if not line or line.isdigit() or 'CÔNG BÁO/Số' in line: continue
            rows.append((line,number))
    return rows


def split_articles(lines):
    articles=[]; current=None; last=(0,'')
    pattern=re.compile(r'^Điều\s+(\d(?:[\d ]*\d)?)([a-zđ]?)\s*[.．]\s*(.*)$',re.I)
    for text,position in lines:
        text=re.sub(r'[ \t]+',' ',text).strip()
        if not text: continue
        if current and text in {'VĂN PHÒNG QUỐC HỘI','CHỦ TỊCH QUỐC HỘI','XÁC THỰC VĂN BẢN HỢP NHẤT','CHỦ NHIỆM'}:
            break
        match=pattern.match(text)
        if match:
            number=match[1].replace(' ','')
            order=(int(number),match[2].lower())
            if order>last and (current is not None or order==(1,'')):
                if current: articles.append(current)
                current={'number':number+match[2],'title':text,'parts':[],'start':position,'end':position}; last=order
        if current:
            current['parts'].append(text); current['end']=position
    if current: articles.append(current)
    if len(articles)<10: raise ValueError(f'Only {len(articles)} articles extracted; source requires inspection')
    return articles


def import_catalog(catalog_path,cache,output):
    catalog=json.loads(catalog_path.read_text(encoding='utf-8')); cache.mkdir(parents=True,exist_ok=True)
    records=[]; reports=[]
    with httpx.Client(trust_env=False,verify=ssl.create_default_context(),timeout=90,follow_redirects=False) as client:
        for item in catalog:
            page=item.get('page')
            if not page:
                index=fetch(client,item['index']); links=Links(); links.feed(index.text)
                found=[urljoin(str(index.url),href) for href,label in links.links
                       if '/van-ban/' in href and item['number'].casefold() in label.casefold()]
                if not found: raise ValueError(f'Cannot locate official detail page: {item["number"]}')
                page=found[0]
            if item.get('direct_pdf'):
                download=page; extension='pdf'
            else:
                response=fetch(client,page); links=Links(); links.feed(response.text)
                choices=[(urljoin(str(response.url),href),label) for href,label in links.links
                         if any(ext in unquote(href).lower() or label.lower().endswith(ext) for ext in ('.docx','.pdf'))]
                preferred=[pair for pair in choices if '.docx' in unquote(pair[0]).lower() or pair[1].lower().endswith('.docx')]
                if not choices: raise ValueError(f'No source attachment: {page}')
                download=(preferred or choices)[0][0]; extension='docx' if preferred else 'pdf'
            target=cache/f'{item["key"]}.{extension}'
            if target.exists(): data=target.read_bytes()
            else:
                data=fetch(client,download).content; target.write_bytes(data)
            if extension=='docx' and not data.startswith(b'PK'): raise ValueError(f'Invalid DOCX: {target}')
            if extension=='pdf' and not data.startswith(b'%PDF'): raise ValueError(f'Invalid PDF: {target}')
            lines=docx_lines(data) if extension=='docx' else pdf_lines(data)
            articles=split_articles(lines); digest=sha256(data).hexdigest()
            for article in articles:
                content='\n'.join(article['parts'])
                records.append({'id':sha256(f'official|{item["number"]}|{article["number"]}|{content}'.encode()).hexdigest()[:32],
                    'source':'official_gazette_law','doc_type':'law','law_id':item['number'],'law_name':item['name'],
                    'article':'Điều '+article['number'],'article_title':article['title'],'content':content,
                    'author':'Văn phòng Quốc hội' if 'VBHN' in item['number'] else 'Quốc hội','source_url':page,
                    'metadata':{'topic_number':item['topic_number'],'subject_title_vi':item['subject'],
                        'enterprise_domain':item['key'],'source_kind':'official_publication',
                        'publication_number':item['number'],'publication_date':item['date'],
                        'publication_scope':'as_published_not_automatically_current',
                        'extraction_scope':'main_body_articles_without_docx_footnotes_or_annexes',
                        'source_file_url':download,'source_file_sha256':digest,'source_format':extension,
                        'source_position_unit':'paragraph' if extension=='docx' else 'page',
                        'source_position_start':article['start'],'source_position_end':article['end']}})
            reports.append({**item,'source_url':page,'download_url':download,'sha256':digest,
                            'format':extension,'articles':len(articles),'last_article':articles[-1]['number']})
            print(f'{item["key"]}: {len(articles)} articles from official {extension.upper()}',flush=True)
    if len({row['id'] for row in records})!=len(records): raise ValueError('Duplicate official article IDs')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in records),encoding='utf-8')
    output.with_suffix('.manifest.json').write_text(json.dumps({'sources':reports,'records':len(records),
        'records_sha256':sha256(output.read_bytes()).hexdigest(),'legal_validity_verified':False},ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',type=Path,default=ROOT/'official/enterprise_sources.json')
    parser.add_argument('--cache',type=Path,default=ROOT/'data/official/enterprise')
    parser.add_argument('--output',type=Path,default=ROOT/'official/enterprise_laws.jsonl')
    args=parser.parse_args(); import_catalog(args.catalog,args.cache,args.output)
