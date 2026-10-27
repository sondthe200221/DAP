"""Freeze source-grounded, AI-authored evaluation cases before measuring retrieval."""
import json
from hashlib import sha256
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.retrieval import read_records
from vietlegal.official import read_official_laws
from vietlegal.domains import DOMAINS,fold

ROOT=Path(__file__).resolve().parents[1]
# Labels are explicit source selections, never selected from retriever output.
SPECS=[
('bankruptcy','Điều 5','Công ty nợ quá hạn chưa trả được thì thế nào được coi là mất khả năng thanh toán?','mất khả năng thanh toán'),
('ip','Điều 87','Công ty thuê đơn vị khác sản xuất hàng mang thương hiệu của mình; ai có quyền đăng ký nhãn hiệu?','sản phẩm mà mình đưa ra thị trường'),
('land','Điều 30','Công ty đang thuê đất trả tiền một lần có được đổi sang trả hằng năm không?','chuyển sang thuê đất thu tiền thuê đất hằng năm'),
('bidding','Điều 23','Bên mời thầu được chọn ngay một nhà thầu trong những trường hợp nào?','Chỉ định thầu'),
('investment','Điều 24','Công ty định làm dự án đầu tư mới; dự án nào phải xin chấp thuận trước?','chấp thuận chủ trương đầu tư'),
('real_estate','Điều 9','Cá nhân muốn kinh doanh bất động sản có bắt buộc lập doanh nghiệp không?','kinh doanh bất động sản'),
('construction','Điều 43','Công ty sắp khởi công nhà xưởng: có trường hợp được miễn giấy phép xây dựng không?','trừ các trường hợp'),
('environment_permits','Điều 39','Nhà máy có phát sinh nước thải thì khi nào phải xin giấy phép môi trường?','nước thải'),
('social_insurance','Điều 2','Người làm việc theo hợp đồng lao động thuộc diện phải đóng bảo hiểm xã hội nào?','hợp đồng lao động'),
('fire_safety','Điều 8','Người đứng đầu cơ sở sản xuất có trách nhiệm gì về phòng cháy chữa cháy?','người đứng đầu cơ sở'),
('road_transport','Điều 62','Đơn vị chở hàng bằng xe tải có được giữ hàng khi khách chưa thanh toán cước không?','Lưu giữ hàng hóa'),
('personal_data','Điều 9','Khách hàng không trả lời yêu cầu xử lý dữ liệu cá nhân thì có được coi là đồng ý không?','im lặng'),
('tax','Điều 33.4.LQ.142','Kế toán khai nhầm căn cứ tính thuế làm số phải nộp thấp đi; tra cứu quy định về hành vi này ở đâu?','Khai sai căn cứ tính thuế'),
('labor','Điều 20.2.LQ.26','Công ty trả lương cho người đang thử việc thấp hơn lương của công việc được không?','85%'),
('accounting','Điều 17.1.LQ.29','Cuối năm đơn vị kế toán cần lập những thành phần nào trong bộ báo cáo tài chính?','Báo cáo tình hình tài chính'),
('insurance','Điều 2.3.LQ.21','Doanh nghiệp mua bảo hiểm tài sản phải cung cấp thông tin gì và đóng phí ra sao?','Kê khai đầy đủ'),
('customs','Điều 26.2.LQ.24','Lô hàng nhập về của công ty cần nộp những giấy tờ gì trong hồ sơ hải quan?','tờ khai hải quan'),
('banking','Điều 22.5.PL.22','Hai công ty ở Việt Nam muốn ghi giá và thanh toán hợp đồng bằng ngoại tệ có được không?','không được thực hiện bằng ngoại hối'),
('digital','Điều 3.1.LQ.4','Doanh nghiệp triển khai hệ thống công nghệ thông tin cần tuân thủ nguyên tắc an toàn thông tin mạng nào?','an toàn thông tin mạng'),
('technology','Điều 19.2.LQ.5','Công ty có thể chuyển giao công nghệ bằng những hình thức nào ngoài hợp đồng độc lập?','Chuyển giao công nghệ độc lập'),
('dispute','Điều 37.9.LQ.33','Bên mua chậm trả tiền, bên bán muốn kiện bằng trọng tài thì thời hạn khởi kiện tính thế nào?','02 năm'),
('enforcement','Điều 30.2.LQ.45','Nhận quyết định thi hành án dân sự rồi thì bên phải trả nợ được tự nguyện thực hiện trong bao lâu?','10 ngày'),
('criminal','Điều 16.1.LQ.75','Một nhân viên phạm tội thì khi nào pháp nhân thương mại cũng phải chịu trách nhiệm hình sự?','nhân danh pháp nhân thương mại'),
('complaints','Điều 18.1.LQ.9','Công ty nhận một quyết định hành chính và muốn khiếu nại thì có bao lâu để thực hiện?','90 ngày'),
('administrative','Điều 39.13.LQ.6','Vi phạm hành chính của doanh nghiệp xảy ra từ lâu thì thời hiệu xử phạt được xác định ra sao?','Thời hiệu'),
('civil','Điều 9.1.LQ.328','Công ty đã đặt cọc mua máy, bên bán đổi ý không giao thì xử lý khoản cọc thế nào?','từ chối việc giao kết'),
('transport','Điều 14.4.LQ.145','Công ty thuê chở hàng bằng tàu biển: hợp đồng vận chuyển hàng hóa bằng đường biển được hiểu thế nào?','hợp đồng'),
('industry','Điều 7.7.LQ.34','Nhà máy sử dụng năng lượng trọng điểm được tự kiểm toán năng lượng hay phải thuê tổ chức bên ngoài?','tự kiểm toán'),
('agriculture','Điều 24.5.LQ.55','Doanh nghiệp mở trang trại chăn nuôi cần đáp ứng điều kiện gì?','chăn nuôi trang trại'),
('resources','Điều 27.1.LQ.51','Doanh nghiệp cung cấp dịch vụ đo đạc và bản đồ cần giấy phép hoạt động như thế nào?','Giấy phép'),
('health','Điều 45.1.LQ.19','Công ty sản xuất thực phẩm phải đáp ứng điều kiện an toàn thực phẩm nào về nơi sản xuất và thiết bị?','địa điểm'),
('advertising_tourism','Điều 41.9.LQ.20','Doanh nghiệp quảng cáo hàng hóa cần giấy tờ chứng minh điều kiện quảng cáo gì?','đăng ký kinh doanh'),
('education','Điều 13.1.LQ.49','Doanh nghiệp muốn mở trường tư thì điều kiện thành lập và cho hoạt động giáo dục khác nhau thế nào?','thành lập'),
('statistics','Điều 31.1.LQ.40','Doanh nghiệp nhận yêu cầu báo cáo thống kê: chế độ báo cáo quy định những nội dung gì?','báo cáo thống kê'),
('public_assets','Điều 28.3.LQ.6','Doanh nghiệp được giao quản lý tài sản công phải tuân thủ nguyên tắc sử dụng nào?','tài sản công'),
('immigration','Điều 1.8.LQ.10','Công ty muốn mời chuyên gia nước ngoài sang làm việc thì điều kiện được cấp thị thực là gì?','hộ chiếu'),
('business','Điều 12.1.LQ.115','Tôi sở hữu cổ phần phổ thông của công ty; tôi có quyền dự họp và biểu quyết không?','biểu quyết'),
('commerce','Điều 34.11.LQ.301','Hợp đồng mua bán giữa hai doanh nghiệp chỉ vi phạm một phần; mức phạt được tính trên toàn bộ hợp đồng hay phần vi phạm?','phần nghĩa vụ hợp đồng bị vi phạm'),
]


def main():
 rows=read_records(ROOT/'data/processed/records.jsonl')+read_official_laws(ROOT/'official/enterprise_laws.jsonl')
 for name in ('44-2021-AL','67-2023-AL'): rows.append(json.loads((ROOT/f'official/{name}.json').read_text(encoding='utf-8')))
 cases=[]
 def case(question,domain,kind,selected=(),status='evidence_only',filters=None,**extra):
  refs=[]
  for row in selected:
   refs.append({'id':row['id'],'article':row['article'],'title':row['article_title'],'source_url':row.get('source_url'),
                'content_sha256':sha256(row['content'].encode()).hexdigest(),'reference_excerpt':row['content'][:1000]})
  cases.append({'id':f'enterprise-v1-{len(cases)+1:03}','question':question,'scope':domain,'kind':kind,
    'expected_status':status,'filters':filters or {},'relevant_ids':[r['id'] for r in selected],
    'references':refs,'reviewed':False,'reviewer':None,'label_origin':'AI-authored, corpus-grounded source selection; not independent legal gold',**extra})
 for domain,article,question,quote in SPECS:
  selected=[r for r in rows if r['article']==article and (not article.split()[-1].isdigit() or r.get('metadata',{}).get('enterprise_domain')==domain)]
  if len(selected)!=1: raise ValueError((domain,article,len(selected)))
  row=selected[0]
  # Literal supporting anchor is manually chosen, independent of retrieval ranking.
  if fold(quote) not in fold(row['content']): raise ValueError(('Source anchor not found',domain,quote))
  case(question,domain,'natural',selected,support_anchor=quote)
  start=max(0,row['content'].casefold().find(quote.casefold())-150)
  cases[-1]['references'][0]['reference_excerpt']=row['content'][start:start+1200]
 base={c['scope']:c for c in cases}
 probes=[
 ('labor','Cong ty tra luong thu viec toi thieu bao nhieu phan tram?'),
 ('tax','Khai khong thue bi phat nhu the nao?'),
 ('land','Doanh nghiep thue dat tra tien mot lan muon chuyen sang tra hang nam?'),
 ('ip','Ben thue gia cong hang co duoc dang ky nhan hieu rieng khong?'),
 ('social_insurance','Nguoi lam theo hop dong lao dong co bat buoc tham gia BHXH?'),
 ('fire_safety','Chu nha xuong co nghia vu gi ve PCCC?'),
 ('dispute','Tranh chap hop dong dua ra trong tai con thoi hieu khoi kien khong?'),
 ('banking','Thanh toan bang ngoai te giua hai cong ty trong nuoc co bi han che?'),
 ('commerce','Phat 8% tren tong hop dong hay gia tri phan nghia vu vi pham?'),
 ('accounting','Bao cao tai chinh cuoi nam cua don vi ke toan gom gi?'),
 ('personal_data','Im lang co dong nghia dong y xu ly du lieu ca nhan?'),
 ('construction','Nha xuong nao duoc mien giay phep xay dung?'),
 ]
 for domain,q in probes:
  original=base[domain]; chosen=[r for r in rows if r['id'] in original['relevant_ids']]
  case(q,domain,'unaccented_or_acronym',chosen,paired_case=original['id'],support_anchor=original['support_anchor'])
 for number in ('44/2021/AL','67/2023/AL'):
  case(f'Tôi cần xem phần nội dung công bố của Án lệ {number}.','precedent','verified_precedent',[r for r in rows if r['article']==number and r.get('metadata',{}).get('precedent_verification')=='verified'])
 for number in ('999/2099/AL','888/2098/AL','777/2097/AL'):
  case(f'Tra cứu Án lệ {number}','precedent','absent_reference',status='no_evidence')
 for q in ('Nấu phở bò bằng nguyên liệu nào?','Thời tiết Đà Nẵng ngày mai thế nào?','Viết một bài thơ về mùa thu.','Công ty tôi muốn chọn thực đơn liên hoan, món nào ngon?','Giám đốc muốn hỏi kết quả bóng đá tối qua.'):
  case(q,'out_of_scope','negative_control',status='out_of_scope')
 for domain in ('commerce','labor','tax','land'):
  case(base[domain]['question']+' Chỉ tra trong mã văn bản KHONG-TON-TAI-EVAL-2026.',domain,'empty_filter',status='no_evidence',filters={'law_id':'KHONG-TON-TAI-EVAL-2026'})
 # Insufficient-fact questions have no complete answer key: assess routing only.
 for domain,q,missing in [
 ('labor','Tôi có được sa thải người này không?',['hành vi','chứng cứ','quy trình','hoàn cảnh người lao động']),
 ('tax','Công ty tôi sẽ bị phạt thuế bao nhiêu tiền?',['hành vi','số tiền','thời điểm','tình tiết']),
 ('civil','Tôi có lấy lại được tiền đặt cọc không?',['thỏa thuận','bên vi phạm','điều kiện hoàn trả']),
 ('investment','Dự án đầu tư của tôi có cần xin chấp thuận không?',['ngành','quy mô','địa điểm','chủ thể'])]:
  case(q,domain,'insufficient_facts',status=None,missing_facts=missing,retrieval_scored=False)
 output=ROOT/'eval/enterprise_68.v2.diagnostic.jsonl'
 if output.exists(): raise FileExistsError('Frozen evaluation exists; create a new version instead')
 data=''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in cases).encode()
 output.write_bytes(data);output.with_suffix('.sha256').write_text(sha256(data).hexdigest())
 manifest={'version':2,'source_anchor_checked_by_ai':True,'cases':len(cases),'domains':len(DOMAINS),'question_sha256':sha256(data).hexdigest(),
 'corpus_sha256':sha256((ROOT/'data/processed/records.jsonl').read_bytes()).hexdigest(),
 'official_laws_sha256':sha256((ROOT/'official/enterprise_laws.jsonl').read_bytes()).hexdigest(),
 'independent_expert_review':False,'frozen_before_retrieval':True,'production_tuning_on_this_set':False,
 'paired_probes_share_reference_articles':True,'annotation_complete':False,
 'limitations':['AI authored after reading sources; source-conditioned selection bias','One selected anchor per retrieval case; alternative relevant articles may exist','No temporal legal-validity certification','38 natural questions, one per domain, is small coverage','Unaccented probes share articles with natural questions; not independent held-out']}
 output.with_suffix('.manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
 print('FROZEN',len(cases),sha256(data).hexdigest())

if __name__=='__main__':main()
