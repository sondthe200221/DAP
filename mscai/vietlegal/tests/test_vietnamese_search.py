import pytest
from vietlegal.retrieval import BM25Retriever,tokenize
from vietlegal.pipeline import rule_scope,excerpt

@pytest.mark.parametrize('accented,plain',[
 ('Đơn vị kế toán lập báo cáo tài chính','Don vi ke toan lap bao cao tai chinh'),
 ('nghĩa vụ đóng BHXH','nghia vu dong bao hiem xa hoi'),
 ('trách nhiệm PCCC','trach nhiem phong chay chua chay'),
])
def test_folded_tokens_match_diacritics_and_acronyms(accented,plain):
 assert tokenize(accented,'regex_fold')==tokenize(plain,'regex_fold')


def test_acronym_expansion_is_word_bounded():
 assert tokenize('vatlieu bhxhplus','regex_fold')==['vatlieu','bhxhplus']


def test_accented_source_is_searchable_without_changing_original_content():
 rows=[{'id':'target','content':'Người lao động làm thêm giờ được trả tiền lương.','article_title':'Tiền lương làm thêm giờ'},
       {'id':'other','content':'Người mua hàng trả tiền theo hóa đơn.','article_title':'Mua hàng'},
       {'id':'third','content':'Trách nhiệm quản lý tài sản công.','article_title':'Tài sản'}]
 engine=BM25Retriever(rows,'regex_fold')
 result=engine.search('tien luong lam them gio',1)[0]
 assert result['id']=='target' and result['content']==rows[0]['content']
 assert engine.search('tien luong',5,{'law_id':'not-present'})==[]

@pytest.mark.parametrize('question,expected',[
 ('Thuê gia công hàng mang nhãn hiệu riêng có được đăng ký không?','ip'),
 ('Ben thue gia cong co quyen dang ky nhan hieu khong?','ip'),
 ('Nop thue thu nhap doanh nghiep khi nao?','tax'),
 ('Thue nha xuong co phai khai thue GTGT khong?','tax'),
 ('Doanh nghiep cho thue tai san phai nop thue gi?','tax'),
 ('Cho thue van phong can hop dong gi?','commerce'),
 ('Ben moi thau phai chon nha thau the nao?','bidding'),
 ('Nha xe cho khach co duoc tu choi nguoi gay roi khong?','road_transport'),
 ('Cong ty muon nau mon an cho lien hoan, cho toi cong thuc.','out_of_scope'),
 ('Giám đốc hỏi dự báo thời tiết ngày mai.','out_of_scope'),
 ('Quảng cáo trong bóng đá bị xử phạt thì khiếu nại thế nào?','complaints'),
 ('Công ty ký hợp đồng tài trợ giải bóng đá cần quy định gì?','commerce'),
])
def test_legal_intent_uses_context_not_only_company_vocabulary(question,expected):
 assert rule_scope(question)==expected


def test_unaccented_excerpt_keeps_verbatim_original_offsets():
 content='Phần không liên quan. '*30+'Tiền lương làm thêm giờ được tính theo ngày nghỉ. '+'Các nội dung khác. '*30
 text,start,end=excerpt(content,'tien luong lam them gio',140)
 assert text==content[start:end] and 'Tiền lương làm thêm giờ' in text

def test_compact_folded_scores_equal_reference_bm25():
 import numpy as np
 from rank_bm25 import BM25Okapi
 from vietlegal.retrieval import FoldedPostings
 texts=['Tiền thuê đất và thuế thu nhập. BHXH bắt buộc.',
        'Tiền thuế trả bằng ngoại tệ. thuế thuế.',
        'Trách nhiệm PCCC của chủ cơ sở và cá nhân.']
 original=BM25Okapi([tokenize(t) for t in texts])
 compact=FoldedPostings(original)
 reference=BM25Okapi([tokenize(t,'regex_fold') for t in texts])
 for query in ('thue tien','BHXH bat buoc','trach nhiem PCCC','nonexistent'):
  terms=tokenize(query,'regex_fold')
  assert np.allclose(compact.get_scores(terms),reference.get_scores(terms))


def test_vietnamese_mode_preserves_accented_ranking():
 rows=[{'id':str(i),'article_title':title,'content':body} for i,(title,body) in enumerate([
  ('Thuê tài sản','Công ty cho thuê tài sản.'),('Thuế thu nhập','Công ty nộp thuế thu nhập.'),
  ('Tài sản công','Quản lý tài sản công.')])]
 original=BM25Retriever(rows,'regex'); vietnamese=BM25Retriever(rows,'vietnamese')
 assert [r['id'] for r in original.search('Thuê tài sản',3)]==[r['id'] for r in vietnamese.search('Thuê tài sản',3)]
 assert vietnamese.search('thue tai san',1)[0]['id']=='0'
 assert rule_scope('Hợp đồng chở hàng bằng tàu biển được quy định ra sao?')=='transport'
 assert rule_scope('Khách mua hàng trả chậm thì bên bán có được đòi lãi không?')=='commerce'

def test_then_company_is_not_construction():
 assert rule_scope('Khách mua hàng trả chậm tiền thì công ty bán có được đòi lãi không?')=='commerce'
 assert rule_scope('Khach tra cham thi cong ty co duoc doi lai khong?')=='commerce'
 assert rule_scope('Công ty thi công nhà xưởng cần giấy phép gì?')=='construction'

def test_accented_vat_object_is_not_expanded_as_tax_acronym():
 assert tokenize('vật chất','regex_fold')==['vat','chat']
 assert tokenize('VAT','regex_fold')==['gia','tri','gia','tang']
