"""Pin number/title proofs for laws already present under terse source notes."""
from datetime import datetime,timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
import argparse
from pathlib import Path
import ssl
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.import_official_laws import fetch
from vietlegal.domains import fold
ROOT=Path(__file__).resolve().parents[1]
SOURCES=[
 ('91/2015/QH13','Bộ luật Dân sự','https://congbao.chinhphu.vn/van-ban/luat-so-91-2015-qh13-18397/12968.htm'),
 ('54/2014/QH13','Luật Hải quan','https://congbao.chinhphu.vn/van-ban/luat-so-54-2014-qh13-4248.htm'),
 ('36/2005/QH11','Luật Thương mại','https://vanban.chinhphu.vn/?pageid=27160&docid=14765'),
 ('84/2015/QH13','Luật An toàn, vệ sinh lao động','https://congbao.chinhphu.vn/van-ban/luat-so-84-2015-qh13-15356/10353.htm'),
 ('05/2017/QH14','Luật Quản lý ngoại thương','https://congbao.chinhphu.vn/van-ban/luat-so-05-2017-qh14-24234.htm'),
 ('107/2016/QH13','Luật Thuế xuất khẩu, thuế nhập khẩu','https://congbao.chinhphu.vn/van-ban/luat-so-107-2016-qh13-19621.htm'),
 ('46/2010/QH12','Luật Ngân hàng Nhà nước Việt Nam','https://congbao.chinhphu.vn/van-ban/luat-so-46-2010-qh12-60.htm'),
 ('23/2018/QH14','Luật Cạnh tranh','https://congbao.chinhphu.vn/van-ban/luat-so-23-2018-qh14-26888.htm'),
 ('54/2010/QH12','Luật Trọng tài thương mại','https://congbao.chinhphu.vn/van-ban/luat-so-54-2010-qh12-2994/1218.htm'),
 ('28/2005/PL-UBTVQH11','Pháp lệnh Ngoại hối','https://vanban.chinhphu.vn/?pageid=27160&docid=55835'),
 ('05/2007/QH12','Luật Chất lượng sản phẩm, hàng hóa','https://vanban.chinhphu.vn/?pageid=27160&docid=51259'),
 ('68/2006/QH11','Luật Tiêu chuẩn và quy chuẩn kỹ thuật','https://vanban.chinhphu.vn/?pageid=27160&docid=30035'),
 ('58/2020/QH14','Luật Hòa giải, đối thoại tại Tòa án','https://congbao.chinhphu.vn/van-ban/luat-so-58-2020-qh14-31659/31870.htm'),
 ('02/2011/QH13','Luật Khiếu nại','https://congbao.chinhphu.vn/van-ban/luat-so-02-2011-qh13-1007.htm'),
 ('25/2018/QH14','Luật Tố cáo','https://congbao.chinhphu.vn/van-ban/luat-so-25-2018-qh14-26892.htm'),
 ('36/2018/QH14','Luật Phòng, chống tham nhũng','https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-36-2018-qh14-27808/24729.htm'),
 ('95/2015/QH13','Bộ luật Hàng hải','https://congbao.chinhphu.vn/van-ban/luat-so-95-2015-qh13-18438/13014.htm'),
 ('32/2018/QH14','Luật Chăn nuôi','https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-32-2018-qh14-27796/24706.htm'),
 ('31/2018/QH14','Luật Trồng trọt','https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-31-2018-qh14-27793/24701.htm'),
 ('20/2008/QH12','Luật Đa dạng sinh học','https://vanban.chinhphu.vn/?pageid=27160&docid=81137'),
 ('55/2010/QH12','Luật An toàn thực phẩm','https://congbao.chinhphu.vn/van-ban/luat-so-55-2010-qh12-562/1214.htm'),
 ('105/2016/QH13','Luật Dược','https://congbao.chinhphu.vn/van-ban/luat-so-105-2016-qh13-19626.htm'),
 ('09/2017/QH14','Luật Du lịch','https://congbao.chinhphu.vn/van-ban/luat-so-09-2017-qh14-24241/18448.htm'),
 ('20/2017/QH14','Luật Quản lý nợ công','https://congbao.chinhphu.vn/van-ban/luat-so-20-2017-qh14-25325/20275.htm'),
]

class Headings(HTMLParser):
 def __init__(self):super().__init__();self.active=False;self.parts=[];self.headings=[]
 def handle_starttag(self,tag,attrs):
  if tag in ('h1','h4'):self.active=True;self.parts=[]
 def handle_data(self,data):
  if self.active:self.parts.append(data)
 def handle_endtag(self,tag):
  if tag in ('h1','h4') and self.active:self.headings.append(' '.join(''.join(self.parts).split()));self.active=False

def prepare(extend=False):
 target=ROOT/'official/law_identities.json'
 result=[]
 if target.exists():
  if not extend:raise FileExistsError('Identity proofs already pinned; use --extend to append new number/title proofs')
  from vietlegal.law_identities import read_identities
  result=read_identities(target)
 known={r['number'] for r in result}
 cache=ROOT/'data/official/identity-review';cache.mkdir(parents=True,exist_ok=True)
 with httpx.Client(trust_env=False,verify=ssl.create_default_context(),timeout=90,follow_redirects=False) as client:
  for number,title,url in SOURCES:
   if number in known:continue
   response=fetch(client,url);parser=Headings();parser.feed(response.text)
   headings=[h for h in parser.headings if number in h and fold(title) in fold(h)]
   if not headings:raise ValueError('Official number/title identity mismatch: '+number)
   digest=sha256(response.content).hexdigest();(cache/(digest+'.html')).write_bytes(response.content)
   result.append({'number':number,'title':title,'document_kind':'ordinance' if title.startswith('Pháp lệnh') else 'law','source_url':url,
                  'page_sha256':digest,'heading':headings[0],'checked_on':'2026-10-28',
                  'portal_heading_kind_conflict':fold(headings[0]).startswith('nghi quyet'),
                  'retrieved_at':datetime.now(timezone.utc).isoformat(),
                  'scope':'number_title_only_not_content_or_validity_verification'})
   print(number,title,flush=True)
 data=(json.dumps({'schema_version':1,'identities':result},ensure_ascii=False,indent=2)+'\n').encode()
 target.write_bytes(data)
 target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),'identities':len(result)},indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--extend',action='store_true')
 prepare(parser.parse_args().extend)
