"""Freeze supplementary probes before the Vietnamese retrieval change."""
import json
from hashlib import sha256
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.retrieval import read_records
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]
SPECS=[
 ('labor','Điều 20.2.LQ.98','Nhan vien lam them gio vao ngay nghi le thi tinh luong nhu the nao?','300%'),
 ('commerce','Điều 34.11.LQ.306','Khách mua hàng trả chậm tiền thì công ty bán có được đòi thêm lãi không?','tiền lãi'),
 ('civil','Điều 9.1.LQ.351','Khong thuc hien nghia vu do bat kha khang co phai chiu trach nhiem dan su?','bất khả kháng'),
 ('tax','Điều 33.4.LQ.143','Cửa hàng bán hàng nhưng không xuất hóa đơn thì có thuộc hành vi trốn thuế không?','Không xuất hóa đơn'),
 ('accounting','Điều 17.1.LQ.41','Chung tu va tai lieu ke toan cua cong ty phai luu tru bao lau?','lưu trữ'),
 ('ip','Điều 74','Công ty thuê thiết kế nhãn hiệu chỉ gồm tên gọi thông thường của sản phẩm; có vấn đề về khả năng phân biệt không?','Khả năng phân biệt'),
 ('personal_data','Điều 10','Khach hang muon rut lai su dong y xu ly du lieu ca nhan thi can hinh thuc gi?','rút lại sự đồng ý'),
 ('fire_safety','Điều 25','Nhân viên phát hiện cháy ở công ty phải tham gia chữa cháy trong phạm vi nào?','Người phát hiện cháy'),
 ('road_transport','Điều 58','Nha xe cho khach bang o to co duoc tu choi nguoi gay roi tren xe khong?','Từ chối vận tải hành khách'),
 ('investment','Điều 25','Dự án thuộc diện chấp thuận chủ trương đầu tư thì cơ quan nào có thẩm quyền quyết định?','Thẩm quyền'),
 ('customs','Điều 26.2.LQ.29','Doanh nghiep khai hai quan bang giay hay dien tu theo nguyen tac nao?','phương thức điện tử'),
 ('enforcement','Điều 30.2.LQ.30','Công ty thắng kiện được yêu cầu thi hành án trong thời hạn mấy năm?','05 năm'),
]
if __name__=='__main__':
 rows=read_records(ROOT/'data/processed/records.jsonl')+read_official_laws(ROOT/'official/enterprise_laws.jsonl');cases=[]
 previous=[json.loads(l) for l in (ROOT/'eval/enterprise_68.v2.diagnostic.jsonl').read_text(encoding='utf-8').splitlines()]
 used={i for c in previous for i in c['relevant_ids']}
 def add(q,scope,kind,status='evidence_only',selected=(),anchor=None,filters=None):
  cases.append({'id':f'followup-{len(cases)+1:02}','question':q,'scope':scope,'kind':kind,'expected_status':status,
    'filters':filters or {},'relevant_ids':[r['id'] for r in selected],'support_anchor':anchor,
    'references':[{'id':r['id'],'article':r['article'],'title':r['article_title'],'source_url':r['source_url'],
       'content_sha256':sha256(r['content'].encode()).hexdigest(),'reference_excerpt':r['content'][:1000]} for r in selected],
    'reviewed':False,'reviewer':None,'label_origin':'AI source-grounded supplementary probes frozen before implementation; not expert gold'})
 for scope,article,q,anchor in SPECS:
  chosen=[r for r in rows if r['article']==article and ('.' in article or r.get('metadata',{}).get('enterprise_domain')==scope)]
  assert len(chosen)==1 and chosen[0]['id'] not in used
  assert anchor.casefold() in chosen[0]['content'].casefold()
  add(q,scope,'supplementary',selected=chosen,anchor=anchor)
 for q in ('Cong ty muon nau mon an cho tiec tat nien, cho toi cong thuc.','Giám đốc muốn biết dự báo thời tiết cuối tuần.','Công ty tổ chức giải bóng đá, đội nào thắng tối qua?','Tôi muốn mua cổ phần công ty, cổ đông có quyền biểu quyết không?','Thue van phong lam viec thi hop dong co can ghi thoi han?','Doanh nghiệp bị xử phạt vì quảng cáo trong bóng đá thì khiếu nại thế nào?'):
  scope=('business' if 'cổ phần' in q else 'commerce' if 'Thue van phong' in q else 'complaints' if 'khiếu nại' in q else 'out_of_scope')
  add(q,scope,'negative_control' if scope=='out_of_scope' else 'routing_control','out_of_scope' if scope=='out_of_scope' else 'evidence_only')
 for scope,q in [('labor','Công ty phải trả tiền lương làm thêm giờ thế nào?'),('ip','Nhãn hiệu của công ty có khả năng phân biệt không?')]:
  add(q,scope,'empty_filter','no_evidence',filters={'law_id':'FOLLOWUP-NOT-IN-CORPUS'})
 p=ROOT/'eval/enterprise_followup20.v1.diagnostic.jsonl'
 if p.exists():raise FileExistsError('Frozen suite exists')
 data=''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in cases).encode();p.write_bytes(data)
 digest=sha256(data).hexdigest();p.with_suffix('.sha256').write_text(digest)
 p.with_suffix('.manifest.json').write_text(json.dumps({'cases':len(cases),'question_sha256':digest,
  'corpus_sha256':sha256((ROOT/'data/processed/records.jsonl').read_bytes()).hexdigest(),
  'official_laws_sha256':sha256((ROOT/'official/enterprise_laws.jsonl').read_bytes()).hexdigest(),
  'independent_expert_review':False,'frozen_before_implementation':True,'reference_ids_disjoint_from_enterprise68':True,
  'limitations':['AI authored with access to source articles','Twelve selected anchors, not exhaustive relevant-source labels','Supplementary set not an independent expert heldout']},ensure_ascii=False,indent=2),encoding='utf-8')
 print('Frozen',len(cases),digest)
