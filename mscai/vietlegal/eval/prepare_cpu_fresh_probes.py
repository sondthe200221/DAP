"""Freeze fresh source-disjoint probes before selecting the CPU retrieval profile."""
from hashlib import sha256
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SPECS=[
 ('labor','Điều 20.2.LQ.27','Nhan vien thu viec dat yeu cau thi cong ty phai thong bao va lam gi tiep?','thông báo kết quả'),
 ('tax','Điều 33.4.LQ.136','Mức phạt vi phạm thuế đối với tổ chức và cá nhân khác nhau theo nguyên tắc nào?','nguyên tắc'),
 ('business','Điều 12.1.LQ.50','Thành viên công ty TNHH phải góp vốn và chịu trách nhiệm về khoản nợ công ty thế nào?','Góp đủ'),
 ('commerce','Điều 34.11.LQ.294','Trong trường hợp nào bên vi phạm hợp đồng thương mại được miễn trách nhiệm?','miễn trách nhiệm'),
 ('civil','Điều 9.1.LQ.335','Mot ben bao lanh cho doi tac thi khi nao phai thuc hien nghia vu thay?','người thứ ba'),
 ('customs','Điều 26.2.LQ.25','Doanh nghiệp cần nộp tờ khai và hồ sơ hải quan hàng nhập trong thời hạn nào?','Thời hạn'),
 ('accounting','Điều 17.1.LQ.13','Tẩy xóa hay khai man chứng từ kế toán của công ty có thuộc hành vi bị nghiêm cấm không?','tẩy xóa'),
 ('health','Điều 45.1.LQ.34','Cơ sở sản xuất thực phẩm cần đáp ứng điều kiện nào để được cấp giấy chứng nhận an toàn thực phẩm?','Giấy chứng nhận'),
 ('ip','Điều 93','Bang doc quyen sang che cua cong ty co hieu luc bao nhieu nam ke tu luc nop don?','hai mươi năm'),
 ('land','Điều 31','Công ty đang sử dụng đất phải tuân thủ những nghĩa vụ chung nào về mục đích và ranh giới?','đúng mục đích'),
 ('bankruptcy','Điều 38','Chủ nợ nào có quyền yêu cầu áp dụng thủ tục phá sản doanh nghiệp?','Chủ nợ'),
 ('construction','Điều 46','Doanh nghiep de nghi cap giay phep xay dung co quyen yeu cau co quan cap phep lam gi?','Quyền và trách nhiệm'),
 ('environment_permits','Điều 40','Giấy phép môi trường của cơ sở phải thể hiện những nội dung cấp phép nào?','Nội dung giấy phép'),
 ('social_insurance','Điều 33','Nguoi lao dong phai dong BHXH bat buoc theo muc va phuong thuc nao?','Mức đóng'),
 ('fire_safety','Điều 11','Công ty có nhà ở kết hợp sản xuất kinh doanh có thuộc đối tượng kiểm tra về phòng cháy chữa cháy không?','Nhà ở'),
 ('personal_data','Điều 19','Trường hợp nào doanh nghiệp được xử lý dữ liệu cá nhân mà không cần chủ thể đồng ý?','Các trường hợp'),
]
if __name__=='__main__':
 raw_ids={s[1] for s in SPECS if '.' in s[1]};by_article={}
 for line in (ROOT/'data/processed/records.jsonl').open(encoding='utf-8'):
  r=json.loads(line)
  if r['article'] in raw_ids:by_article[(None,r['article'])]=r
 for line in (ROOT/'official/enterprise_laws.jsonl').open(encoding='utf-8'):
  r=json.loads(line);by_article[(r['metadata']['enterprise_domain'],r['article'])]=r
 old=[]
 for name in ('enterprise_68.v2.diagnostic.jsonl','enterprise_followup20.v1.diagnostic.jsonl'):
  old.extend(json.loads(l) for l in (ROOT/'eval'/name).read_text(encoding='utf-8').splitlines())
 used={i for c in old for i in c['relevant_ids']};cases=[]
 def add(q,scope,kind,status='evidence_only',row=None,anchor=None,filters=None):
  refs=[]
  if row:
   assert row['id'] not in used and anchor.casefold() in row['content'].casefold(),(scope,anchor)
   refs=[{'id':row['id'],'article':row['article'],'title':row['article_title'],'source_url':row['source_url'],
     'content_sha256':sha256(row['content'].encode()).hexdigest(),'reference_excerpt':row['content'][:1200]}]
  cases.append({'id':f'cpu-fresh-{len(cases)+1:02}','question':q,'scope':scope,'kind':kind,'expected_status':status,
    'filters':filters or {},'relevant_ids':[row['id']] if row else [],'references':refs,'support_anchor':anchor,
    'reviewed':False,'reviewer':None,'label_origin':'AI-authored source-disjoint fresh probes; not expert legal gold'})
 for scope,article,q,anchor in SPECS:
  row=by_article[(None if '.' in article else scope,article)]
  if scope=='tax':anchor='xử phạt'
  if scope=='customs':anchor='Thời hạn nộp tờ khai'
  add(q,scope,'fresh_probe',row=row,anchor=anchor)
 for q in ('Công ty muốn dự báo thời tiết cho chuyến picnic, mai có mưa không?','Giám đốc cần công thức nấu món ăn cho gia đình.','Viết một bài thơ vui cho công ty.','Ai thắng trong kết quả bóng đá hôm qua?'):
  add(q,'out_of_scope','negative_control','out_of_scope')
 for q,scope in [('Thời gian kết thúc thử việc của nhân viên cần thông báo ra sao?','labor'),('Giấy phép môi trường gồm nội dung gì?','environment_permits')]:
  add(q,scope,'empty_filter','no_evidence',filters={'law_id':'CPU-FRESH-MISSING'})
 p=ROOT/'eval/enterprise_cpu_fresh22.v1.diagnostic.jsonl'
 if p.exists():raise FileExistsError('Fresh probes already frozen')
 data=''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in cases).encode();p.write_bytes(data)
 digest=sha256(data).hexdigest();p.with_suffix('.sha256').write_text(digest)
 p.with_suffix('.manifest.json').write_text(json.dumps({'cases':len(cases),'question_sha256':digest,
  'corpus_sha256':sha256((ROOT/'data/processed/records.jsonl').read_bytes()).hexdigest(),
  'official_laws_sha256':sha256((ROOT/'official/enterprise_laws.jsonl').read_bytes()).hexdigest(),
  'independent_expert_review':False,'source_ids_disjoint_from_previous_88':True,
  'frozen_before_cpu_profile_selection':True,'purpose':'Run only after selecting a profile on known diagnostics; record failures without tuning this version',
  'limitations':['AI source-conditioned questions','One selected source per question, not exhaustive labels','Not independent legal-expert gold']},ensure_ascii=False,indent=2),encoding='utf-8')
 print('FROZEN fresh probes',len(cases),digest)
