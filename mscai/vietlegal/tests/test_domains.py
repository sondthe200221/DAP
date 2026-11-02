import pytest
from vietlegal.domains import domain_coverage
from vietlegal.pipeline import rule_scope,Pipeline
from tests.test_pipeline import ROWS,config


@pytest.mark.parametrize('question,expected',[
    ('Công ty lập báo cáo tài chính khi nào?','accounting'),
    ('Cong ty can kiem toan doc lap khong?','accounting'),
    ('Bảo hiểm hàng hóa bồi thường thế nào?','insurance'),
    ('Doanh nghiệp mua ngoại tệ để thanh toán được không?','banking'),
    ('Hàng nhập khẩu phải khai hải quan thế nào?','customs'),
    ('Đăng ký thế chấp tài sản của doanh nghiệp ra sao?','civil'),
    ('Hợp đồng trọng tài thương mại có hiệu lực khi nào?','dispute'),
    ('Cưỡng chế thi hành án đối với doanh nghiệp thế nào?','enforcement'),
    ('Công ty có được dùng hai con dấu không?','administrative'),
    ('Trách nhiệm hình sự của pháp nhân thương mại?','criminal'),
    ('Khiếu nại quyết định xử phạt của doanh nghiệp?','complaints'),
    ('Tiêu chuẩn kỹ thuật của sản phẩm xuất bán?','technology'),
    ('An ninh mạng đối với công ty cung cấp phần mềm?','digital'),
    ('Công ty quảng cáo sai sự thật bị xử lý thế nào?','advertising_tourism'),
    ('Điều kiện an toàn thực phẩm khi mở nhà máy?','health'),
    ('Doanh nghiệp kinh doanh vận tải tàu biển cần gì?','transport'),
    ('Quy định sử dụng năng lượng tiết kiệm trong nhà máy?','industry'),
    ('Điều kiện kinh doanh giống vật nuôi?','agriculture'),
    ('Doanh nghiệp phải lập báo cáo thống kê nào?','statistics'),
    ('Công ty được thuê tài sản công không?','public_assets'),
    ('Thủ tục thị thực cho nhà đầu tư nước ngoài?','immigration'),
    ('Công ty phải đóng BHXH cho người lao động không?','social_insurance'),
    ('Công ty mất khả năng thanh toán có phải phá sản không?','bankruptcy'),
    ('Đăng ký nhãn hiệu cho doanh nghiệp thế nào?','ip'),
    ('Công ty thuê đất xây dựng nhà máy được không?','land'),
    ('Nhà thầu có được chỉ định thầu không?','bidding'),
    ('Nhà đầu tư xin chủ trương đầu tư ở đâu?','investment'),
    ('Doanh nghiệp kinh doanh bất động sản cần điều kiện gì?','real_estate'),
    ('Xin giấy phép xây dựng nhà xưởng thế nào?','construction'),
    ('Công ty cần giấy phép môi trường khi nào?','environment_permits'),
    ('Doanh nghiệp có phải thẩm duyệt PCCC không?','fire_safety'),
    ('Phù hiệu xe kinh doanh vận tải đường bộ?','road_transport'),
    ('Bảo vệ dữ liệu cá nhân của khách hàng?','personal_data'),
    ('Khai khống thuế bị phạt như thế nào?','tax'),
    ('Án lệ 44/2021/AL nói gì?','precedent'),
    ('Cách nấu phở bò tại nhà?','out_of_scope'),
    ('Thời tiết Hà Nội ngày mai?','out_of_scope'),
])
def test_enterprise_legal_intents_are_recognized_without_a_model(question,expected):
    assert rule_scope(question)==expected


def test_background_topic_does_not_claim_a_missing_specialized_law():
    rows=[{'doc_type':'law','metadata':{'topic_number':43,'subject_title_vi':'Kiến trúc'}}]
    coverage={area['key']:area for area in domain_coverage(rows)}
    assert coverage['construction']['available'] is False
    assert coverage['real_estate']['available'] is False
    rows.append({'doc_type':'law','metadata':{'topic_number':43,'subject_title_vi':'Xây dựng'}})
    assert next(area for area in domain_coverage(rows) if area['key']=='construction')['available'] is True


def test_missing_legal_area_is_not_rejected_as_outside_enterprise_scope():
    answer=Pipeline(ROWS,config()).answer('Đăng ký nhãn hiệu cho doanh nghiệp thế nào?')
    assert answer['scope']=='ip' and answer['status']=='no_evidence'
    assert not answer['evidence'] and 'Sở hữu trí tuệ' in answer['answer']


def test_unaccented_land_rental_is_not_tax():
    assert rule_scope("Doanh nghiep thue dat tra tien hang nam?")=="land"


@pytest.mark.parametrize('question,expected',[
    ('Thành viên TNHH chịu trách nhiệm về nợ công ty thế nào?','business'),
    ('Tai san cong ty TNHH duoc quan ly the nao?','business'),
    ('Công ty có nghĩa vụ bảo vệ ranh giới thửa đất đang sử dụng không?','land'),
    ('Cong ty dang su dung dat phai lam gi?','land'),
    ('Nợ công của quốc gia được quản lý như thế nào?','public_assets'),
    ('Công ty được thuê tài sản công của Nhà nước không?','public_assets'),
])
def test_company_nouns_do_not_collide_with_public_assets(question,expected):
    assert rule_scope(question)==expected
