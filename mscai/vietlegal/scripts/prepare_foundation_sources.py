"""Prepare a separate foundation-law batch; preserve every previously pinned source."""
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
import json
import ssl
import sys
from urllib.parse import urljoin,unquote
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.import_official_laws import fetch,Links,docx_lines,pdf_lines
from scripts.import_foundations import foundation_articles
ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'data/official/foundations-20261028'
CATALOG=ROOT/'official/foundation_sources_20261028.json'
SOURCES=[
 ('credit','100/VBHN-VPQH','Luật Các tổ chức tín dụng — hợp nhất 22/04/2026','van-ban-hop-nhat-so-100-vbhn-vpqh-469442.htm','2026-04-22',None,'banking',22),
 ('data','42/VBHN-VPQH','Luật Dữ liệu — hợp nhất 16/03/2026','van-ban-hop-nhat-so-42-vbhn-vpqh-469127.htm','2026-03-16',None,'personal_data',3),
 ('cybersecurity','116/2025/QH15','Luật An ninh mạng','luat-so-116-2025-qh15-468678/61574.htm','2025-12-10','2026-07-01','digital',3),
 ('vocational','124/2025/QH15','Luật Giáo dục nghề nghiệp','luat-so-124-2025-qh15-468685.htm','2025-12-10','2026-01-01','education',13),
 ('employment','74/2025/QH15','Luật Việc làm','luat-so-74-2025-qh15-45562.htm','2025-06-16','2026-01-01','social_insurance',20),
 ('water','86/VBHN-VPQH','Luật Tài nguyên nước — hợp nhất 27/03/2026','van-ban-hop-nhat-so-86-vbhn-vpqh-469261.htm','2026-03-27',None,'resources',27),
 ('geology','53/VBHN-VPQH','Luật Địa chất và khoáng sản — hợp nhất 23/03/2026','van-ban-hop-nhat-so-53-vbhn-vpqh-469183.htm','2026-03-23',None,'resources',27),
 ('electronic_transactions','20/2023/QH15','Luật Giao dịch điện tử','luat-so-20-2023-qh15-39848/45939.htm','2023-06-22','2024-07-01','digital',3),
 ('anti_money_laundering','14/2022/QH15','Luật Phòng, chống rửa tiền','luat-so-14-2022-qh15-38303.htm','2022-11-15','2023-03-01','criminal',16),
]

def prepare(entries=None,cache=None,catalog=None,pdf_extractor=pdf_lines):
 cache=Path(cache or CACHE);catalog=Path(catalog or CATALOG)
 cache.mkdir(parents=True,exist_ok=True)
 if catalog.exists():
  sources=json.loads(catalog.read_text(encoding='utf-8'))
  with httpx.Client(trust_env=False,verify=ssl.create_default_context(),timeout=90,follow_redirects=False) as client:
   for s in sources:
    for f in s['files']:
     path=cache/f"{s['key']}-part{f['part']}.{f['format']}"
     if not path.exists():
      data=fetch(client,f['url']).content
      if sha256(data).hexdigest()!=f['sha256']:raise ValueError('Pinned source drift')
      path.write_bytes(data)
     if sha256(path.read_bytes()).hexdigest()!=f['sha256']:raise ValueError('Pinned cache drift')
  print('Pinned foundation files verified.');return
 sources=[]
 with httpx.Client(trust_env=False,verify=ssl.create_default_context(),timeout=90,follow_redirects=False) as client:
  for key,number,name,slug,published,effective,domain,topic in (entries or SOURCES):
   page='https://congbao.chinhphu.vn/van-ban/'+slug
   response=fetch(client,page);links=Links();links.feed(response.text)
   if number not in response.text:raise ValueError('Source identity mismatch: '+number)
   (cache/f'{key}.html').write_bytes(response.content)
   choices=list(dict.fromkeys(urljoin(str(response.url),url) for url,_ in links.links
                 if any(ext in unquote(url).lower() for ext in ('.docx','.pdf'))))
   docxs=[url for url in choices if '.docx' in unquote(url).lower()]
   downloads=docxs or [url for url in choices if '.pdf' in unquote(url).lower()]
   if not downloads:raise ValueError('No official attachment: '+number)
   lines=[];files=[]
   for part,url in enumerate(downloads,1):
    extension='docx' if docxs else 'pdf';path=cache/f'{key}-part{part}.{extension}'
    if not path.exists():path.write_bytes(fetch(client,url).content)
    data=path.read_bytes()
    if not data.startswith(b'PK' if docxs else b'%PDF'):raise ValueError('Invalid file format')
    lines.extend((text,part*100000+pos) for text,pos in (docx_lines(data) if docxs else pdf_extractor(data)))
    files.append({'url':url,'sha256':sha256(data).hexdigest(),'format':extension,'part':part})
   articles=foundation_articles(lines)
   (cache/f'{key}.lines.json').write_text(json.dumps(lines,ensure_ascii=False),encoding='utf-8')
   sources.append({'key':key,'number':number,'name':name,'source_url':page,'files':files,
      'publication_date':published,'effective_from':effective,'enterprise_domain':domain,'topic_number':topic,
      'retrieved_at':datetime.now(timezone.utc).isoformat(),'source_page_sha256':sha256(response.content).hexdigest(),
      'articles':len(articles),'last_article':articles[-1]['number'],'position_unit':'paragraph' if docxs else 'page',
      'author':'Chính phủ' if 'NĐ-CP' in number else ('Văn phòng Quốc hội' if 'VBHN' in number else 'Quốc hội'),
      'version_scope':'dated_publication_not_certified_latest','effective_date_basis':'article_text_crosscheck_required_not_portal_metadata'})
   print(number,len(articles),articles[-1]['title'],flush=True)
 catalog.write_text(json.dumps(sources,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':prepare()
