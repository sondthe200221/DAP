"""Download a bounded catalog of official documents and inspect article extraction."""
import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import ssl
import re
from urllib.parse import urljoin, unquote
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.import_official_laws import fetch, Links, pdf_lines, docx_lines

ROOT=Path(__file__).resolve().parents[1]
SOURCES=[
    ('tax_management','108/2025/QH15','Luật Quản lý thuế','luat-so-108-2025-qh15-468670.htm','2025-12-10','2026-07-01','tax',33),
    ('personal_data_decree','356/2025/NĐ-CP','Quy định chi tiết Luật Bảo vệ dữ liệu cá nhân','nghi-dinh-so-356-2025-nd-cp-468371/61065.htm','2025-12-31','2026-01-01','personal_data',3),
    ('business_registration','168/2025/NĐ-CP','Về đăng ký doanh nghiệp','nghi-dinh-so-168-2025-nd-cp-45354/57297.htm','2025-06-30','2025-07-01','business',12),
    ('business_registration_amendment','296/2026/NĐ-CP','Sửa đổi Nghị định 168/2025/NĐ-CP về đăng ký doanh nghiệp','nghi-dinh-so-296-2026-nd-cp-470177/67429.htm','2026-07-23','2026-07-23','business',12),
    ('business_law_amendment','76/2025/QH15','Sửa đổi, bổ sung một số điều của Luật Doanh nghiệp','luat-so-76-2025-qh15-45505/57568.htm','2025-06-17','2025-07-01','business',12),
    ('corporate_income_tax','67/2025/QH15','Luật Thuế thu nhập doanh nghiệp','luat-so-67-2025-qh15-45557/57755.htm','2025-06-14','2025-10-01','tax',33),
    ('corporate_income_tax_decree','320/2025/NĐ-CP','Quy định chi tiết và hướng dẫn thi hành Luật Thuế thu nhập doanh nghiệp','nghi-dinh-so-320-2025-nd-cp-46841.htm','2025-12-15','2025-12-15','tax',33),
    ('corporate_income_tax_circular','20/2026/TT-BTC','Quy định chi tiết Luật Thuế thu nhập doanh nghiệp và Nghị định 320/2025/NĐ-CP','thong-tu-so-20-2026-tt-btc-469144.htm','2026-03-12','2026-03-12','tax',33),
    ('corporate_income_tax_amendment','141/2026/NĐ-CP','Sửa đổi Nghị định 68/2026/NĐ-CP và Nghị định 320/2025/NĐ-CP','nghi-dinh-so-141-2026-nd-cp-469455.htm','2026-04-29','2026-01-01','tax',33),
    ('vat_consolidated','114/VBHN-VPQH','Luật Thuế giá trị gia tăng — bản hợp nhất ngày 20/05/2026','van-ban-hop-nhat-so-114-vbhn-vpqh-469597.htm','2026-05-20',None,'tax',33),
    ('vat_decree_consolidated','18/VBHN-BTC','Nghị định quy định chi tiết Luật Thuế giá trị gia tăng — bản hợp nhất ngày 04/06/2026','van-ban-hop-nhat-so-18-vbhn-btc-469709/65685.htm','2026-06-04',None,'tax',33),
]

def articles_from_lines(lines):
    """Split only unquoted, sequential main-body headings; preserve nested amendments."""
    articles=[];current=None
    for text,position in lines:
        text=re.sub(r'[ \t]+',' ',text).strip()
        if not text:continue
        if current and (text in {'Nơi nhận:','TM. CHÍNH PHỦ','CHỦ TỊCH QUỐC HỘI','VĂN PHÒNG QUỐC HỘI','XÁC THỰC VĂN BẢN HỢP NHẤT'}
                        or text.startswith(('Phụ lục I','PHỤ LỤC I'))):break
        heading=text
        spaced=re.match(r'^Đ\s*i\s*ề\s*u\s+([\d\s]+)\.\s*(.+)',text)
        if spaced:heading='Điều '+spaced[1].replace(' ','')+'. '+spaced[2]
        match=re.match(r'^Điều\s+(\d+)\.\s*(.+)',heading)
        if match and int(match[1])==len(articles)+1:
            current={'number':match[1],'title':heading,'parts':[],'start':position,'end':position};articles.append(current)
        if current:current['parts'].append(text);current['end']=position
    if not articles:raise ValueError('No sequential main-body articles; inspect source')
    return articles

def prepare():
    cache=ROOT/'data/official/priority3';cache.mkdir(parents=True,exist_ok=True)
    pinned=ROOT/'official/legal_update_sources.json'
    if pinned.exists():
        for source in json.loads(pinned.read_text(encoding='utf-8')):
            for item in source['files']:
                file=cache/f"{source['key']}-part{item['part']}.{item['format']}"
                if not file.exists():
                    with httpx.Client(trust_env=False,verify=ssl.create_default_context(),timeout=90,follow_redirects=False) as client:
                        file.write_bytes(fetch(client,item['url']).content)
                if sha256(file.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Pinned source file drift')
        print('Pinned catalog and source files verified; existing publication identities preserved.')
        return
    sources=[]
    with httpx.Client(trust_env=False,verify=ssl.create_default_context(),timeout=90,follow_redirects=False) as client:
        for key,number,name,slug,issued,effective,domain,topic in SOURCES:
            page='https://congbao.chinhphu.vn/van-ban/'+slug
            response=fetch(client,page); html=response.content
            links=Links();links.feed(response.text)
            choices=list(dict.fromkeys(urljoin(str(response.url),url) for url,label in links.links
                         if '.docx' in unquote(url).lower() or '.pdf' in unquote(url).lower()))
            docxs=[url for url in choices if '.docx' in unquote(url).lower()]
            downloads=docxs or [url for url in choices if '.pdf' in unquote(url).lower()]
            if not downloads:raise ValueError(f'No official attachment for {number}')
            if number not in response.text:raise ValueError(f'Official identity mismatch: {number}')
            (cache/f'{key}.html').write_bytes(html)
            lines=[];files=[];unit='paragraph' if docxs else 'page'
            for part,download in enumerate(downloads,1):
                extension='docx' if docxs else 'pdf';target=cache/f'{key}-part{part}.{extension}'
                if not target.exists():target.write_bytes(fetch(client,download).content)
                data=target.read_bytes()
                if not data.startswith(b'PK' if docxs else b'%PDF'):raise ValueError('Invalid attachment')
                extracted=docx_lines(data) if docxs else pdf_lines(data)
                lines.extend((text,part*100000+position) for text,position in extracted)
                files.append({'url':download,'sha256':sha256(data).hexdigest(),'format':extension,'part':part})
            (cache/f'{key}.lines.json').write_text(json.dumps(lines,ensure_ascii=False),encoding='utf-8')
            articles=articles_from_lines(lines)
            item={'key':key,'number':number,'name':name,'source_url':page,'files':files,
                  'publication_date':issued,'effective_from':effective,'enterprise_domain':domain,'topic_number':topic,
                  'retrieved_at':datetime.now(timezone.utc).isoformat(),
                  'source_page_sha256':sha256(html).hexdigest(),'articles':len(articles),'last_article':articles[-1]['number'],
                  'position_unit':unit,'author':'Chính phủ' if 'NĐ-CP' in number else 'Bộ Tài chính' if 'BTC' in number else 'Văn phòng Quốc hội' if 'VBHN' in number else 'Quốc hội'}
            sources.append(item)
            print(json.dumps(item,ensure_ascii=False),flush=True)
    (ROOT/'official/legal_update_sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':prepare()
