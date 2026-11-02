"""Enterprise legal areas and observable source coverage, independent of models."""
from dataclasses import dataclass
import re
import unicodedata


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFD',str(text).casefold().replace('đ','d'))
                   if unicodedata.category(c)!='Mn')


@dataclass(frozen=True)
class Domain:
    key: str
    label: str
    topics: tuple[int,...]
    terms: tuple[str,...]
    required_subjects: tuple[str,...]=()
    note: str=''
    categories: tuple[str,...]=('Civil','Commercial','Administrative')


# Specialized areas precede broad company/contract vocabulary. Missing subjects
# remain recognized legal intents and produce missing-evidence responses.
DOMAINS=(
    Domain('bankruptcy','Phá sản và phục hồi doanh nghiệp',(12,37),('phá sản','mất khả năng thanh toán','phục hồi doanh nghiệp'),('phá sản',)),
    Domain('ip','Sở hữu trí tuệ',(29,),('sở hữu trí tuệ','nhãn hiệu','bản quyền','quyền tác giả','sáng chế','kiểu dáng công nghiệp','bí mật kinh doanh'),('sở hữu trí tuệ',)),
    Domain('land','Đất đai',(11,),('đất đai','thuê đất','giao đất','sổ đỏ','quyền sử dụng đất','chuyển mục đích sử dụng đất','thu hồi đất'),('đất đai',)),
    Domain('bidding','Đấu thầu và mua sắm công',(34,28),('đấu thầu','hồ sơ mời thầu','hồ sơ dự thầu','chỉ định thầu','mua sắm công'),('đấu thầu',)),
    Domain('investment','Đầu tư và dự án đầu tư',(34,),('đầu tư','giấy chứng nhận đăng ký đầu tư','chủ trương đầu tư','góp vốn nước ngoài','fdi','ppp'),('đầu tư',)),
    Domain('real_estate','Kinh doanh bất động sản và nhà ở',(43,),('bất động sản','kinh doanh nhà ở','môi giới nhà','sàn giao dịch bất động sản'),('kinh doanh bất động sản','nhà ở')),
    Domain('construction','Xây dựng và giấy phép xây dựng',(43,),('giấy phép xây dựng','thi công','công trình xây dựng','hợp đồng xây dựng'),('xây dựng',)),
    Domain('environment_permits','Bảo vệ môi trường và giấy phép môi trường',(21,),('giấy phép môi trường','đánh giá tác động môi trường','bảo vệ môi trường','xử lý nước thải','xả thải'),('bảo vệ môi trường',)),
    Domain('social_insurance','Bảo hiểm xã hội, thất nghiệp và việc làm',(2,20),('bảo hiểm xã hội','bhxh','bảo hiểm thất nghiệp','chế độ thai sản'),('bảo hiểm xã hội',)),
    Domain('fire_safety','Phòng cháy, chữa cháy',(39,),('phòng cháy','chữa cháy','pccc','cứu nạn cứu hộ'),('phòng cháy',)),
    Domain('road_transport','Vận tải đường bộ',(14,),('vận tải đường bộ','kinh doanh vận tải ô tô','phù hiệu xe','vận tải hàng hóa bằng ô tô'),('đường bộ',)),
    Domain('personal_data','Bảo vệ dữ liệu cá nhân',(3,),('dữ liệu cá nhân','thông tin cá nhân của khách hàng'),('bảo vệ dữ liệu cá nhân',), 'Có nguồn nền về an toàn thông tin; chưa có đề mục chuyên ngành bảo vệ dữ liệu cá nhân.'),
    Domain('tax','Thuế, phí, lệ phí',(33,),('thuế','vat','gtgt','tndn','tncn','hóa đơn','hoá đơn','lệ phí')),
    Domain('labor','Lao động và an toàn, vệ sinh lao động',(20,),('lao động','sa thải','nhân viên','tiền lương','thử việc','nghỉ việc','nghỉ phép','thôi việc','an toàn vệ sinh lao động'),categories=('Labor',)),
    Domain('accounting','Kế toán và kiểm toán',(17,),('kế toán','kiểm toán','báo cáo tài chính','sổ sách','hạch toán','bút toán')),
    Domain('insurance','Bảo hiểm y tế và kinh doanh bảo hiểm',(2,),('bảo hiểm','bhyt','bồi thường bảo hiểm'),note='Đề mục hiện có: bảo hiểm y tế, kinh doanh bảo hiểm; BHXH được kiểm tra riêng.'),
    Domain('customs','Hải quan và thủ tục xuất nhập khẩu',(26,34,33),('hải quan','thông quan','tờ khai hải quan','xuất nhập khẩu','nhập khẩu','xuất khẩu'),('hải quan',)),
    Domain('banking','Ngân hàng, tiền tệ và ngoại hối',(22,9),('ngân hàng','vay vốn','vay tiền','tín dụng','ngoại hối','ngoại tệ','thanh toán quốc tế','hối phiếu'),note='Có nguồn về NHNN, ngoại hối, công cụ chuyển nhượng, bảo hiểm tiền gửi và dân sự; chưa có đề mục Luật Các tổ chức tín dụng.'),
    Domain('digital','Công nghệ thông tin và an toàn, an ninh mạng',(3,1),('an ninh mạng','an toàn thông tin','công nghệ thông tin','tấn công mạng','phần mềm','website','giao dịch điện tử'),note='Chưa xác nhận đủ các văn bản mới về giao dịch điện tử và dữ liệu cá nhân.'),
    Domain('technology','Chuyển giao công nghệ, chất lượng và tiêu chuẩn',(19,),('chuyển giao công nghệ','chất lượng hàng hóa','chất lượng sản phẩm','quy chuẩn','tiêu chuẩn kỹ thuật','đo lường','công nghệ cao')),
    Domain('dispute','Tố tụng, trọng tài và hòa giải',(37,),('khởi kiện','tòa án','tố tụng','trọng tài','hòa giải','thời hiệu khởi kiện','án phí','thẩm quyền xét xử')),
    Domain('enforcement','Thi hành án và thu hồi nghĩa vụ sau bản án',(30,),('thi hành án','chấp hành viên','kê biên','thừa phát lại','cưỡng chế thi hành')),
    Domain('criminal','Trách nhiệm hình sự trong hoạt động kinh doanh',(16,37),('hình sự','pháp nhân thương mại','rửa tiền','lừa đảo','tham ô','hối lộ','chiếm đoạt','buôn lậu'),categories=('Criminal',)),
    Domain('complaints','Khiếu nại, tố cáo và phòng chống tham nhũng',(18,),('khiếu nại','tố cáo','tham nhũng','tiếp công dân')),
    Domain('administrative','Xử phạt hành chính, con dấu và điều kiện an ninh trật tự',(39,),('xử phạt hành chính','vi phạm hành chính','con dấu','an ninh trật tự','tạm giữ tang vật')),
    Domain('civil','Dân sự, tài sản và bảo đảm nghĩa vụ',(9,),('dân sự','thế chấp','cầm cố','bảo lãnh','đặt cọc','bảo đảm','thừa kế','tài sản chung','chuyển nhượng tài sản','nghĩa vụ dân sự','bất khả kháng')),
    Domain('transport','Hàng hải, hàng không và đường thủy',(14,),('hàng hải','hàng không','đường thủy','tàu biển','tàu bay','logistics','vận tải'),note='Vận tải đường bộ được kiểm tra riêng theo nguồn luật đường bộ bổ sung.'),
    Domain('industry','Công nghiệp, dầu khí và năng lượng',(7,),('dầu khí','khuyến công','tiết kiệm năng lượng','sử dụng năng lượng')),
    Domain('agriculture','Nông nghiệp, thủy sản và lâm nghiệp',(24,),('thủy sản','lâm nghiệp','chăn nuôi','trồng trọt','giống cây','giống vật nuôi','thủy lợi','kiểm dịch thực vật')),
    Domain('resources','Tài nguyên, biển và đa dạng sinh học',(21,27,24),('tài nguyên','đa dạng sinh học','đo đạc','bản đồ','viễn thám','khí tượng','môi trường biển'),note='Nguồn có phạm vi hẹp; chưa có đầy đủ pháp luật đất đai, khoáng sản, bảo vệ môi trường.'),
    Domain('health','An toàn thực phẩm, y tế, dược và mỹ phẩm',(45,),('an toàn thực phẩm','vệ sinh thực phẩm','kinh doanh dược','dược phẩm','nhà thuốc','thuốc lá','mỹ phẩm','thiết bị y tế','kinh doanh rượu','phòng dịch')),
    Domain('advertising_tourism','Quảng cáo, du lịch và kinh doanh văn hóa',(41,32),('quảng cáo','du lịch','lữ hành','điện ảnh','xuất bản','biểu diễn','dịch vụ văn hóa','thể thao')),
    Domain('education','Kinh doanh và hoạt động giáo dục',(13,),('giáo dục','trường tư','trung tâm ngoại ngữ','đào tạo nghề','cơ sở đào tạo')),
    Domain('statistics','Thống kê và báo cáo thống kê',(31,),('thống kê','báo cáo thống kê')),
    Domain('public_assets','Tài sản công, nợ công và dự trữ nhà nước',(28,),('tài sản công','nợ công','dự trữ nhà nước')),
    Domain('immigration','Xuất nhập cảnh và cư trú của người nước ngoài',(1,),('nhập cảnh','xuất cảnh','thị thực','visa','cư trú của người nước ngoài')),
    Domain('business','Doanh nghiệp và hợp tác xã',(12,),('doanh nghiệp','công ty','cổ đông','vốn điều lệ','hợp tác xã','thành lập','giám đốc','doanh nhân','tnhh','cổ phần')),
    Domain('commerce','Thương mại, cạnh tranh và người tiêu dùng',(34,),('thương mại','hợp đồng','phạt vi phạm','chứng khoán','mua bán','hàng hóa','bồi thường','giao hàng','chậm thanh toán','cạnh tranh','người tiêu dùng','thương mại điện tử','nhượng quyền')),
)
BY_KEY={domain.key:domain for domain in DOMAINS}

# Conversational vocabulary supplements statutory names, without selecting a law ID.
DOMAIN_ALIASES={'bidding':('nhà thầu','bên mời thầu','mời thầu'),
                'land':('sử dụng đất','thửa đất','ranh giới đất'),
                'road_transport':('xe tải','nhà xe','xe khách'),
                'personal_data':('luật dữ liệu','dữ liệu cốt lõi','dữ liệu quan trọng','dịch vụ dữ liệu','sàn dữ liệu','môi giới dữ liệu'),
                'social_insurance':('luật việc làm','dịch vụ việc làm','đăng ký lao động','trợ cấp thất nghiệp','bhtn'),
                'resources':('địa chất','khoáng sản','đất hiếm','khai thác nước','nước dưới đất'),
                'commerce':('mua hàng','bán hàng','tiền hàng','đòi lãi')}


def clearly_nonlegal(question):
    q=fold(question)
    nonlegal=('thoi tiet','du bao mua','ket qua bong da','doi nao thang','cong thuc nau',
              'nau mon','nau pho','thuc don','mon nao ngon','viet bai tho','viet mot bai tho')
    legal=('phap luat','quy dinh','quyen','nghia vu','hop dong','xu phat','bi phat','khieu nai',
           'khoi kien','trach nhiem','giay phep','thanh lap','dang ky','boi thuong','tranh chap',
           'co duoc','co can','co phai','duoc phep','bi cam','hoa don','thue thu nhap')
    return any(term in q for term in nonlegal) and not any(term in q for term in legal)


def insurance_subject(question):
    """Only disambiguate explicit single-insurance intent; mixed questions stay broad."""
    q=fold(question)
    social=bool(re.search(r'\b(?:bao hiem xa hoi|bhxh)\b',q))
    unemployment=bool(re.search(r'\b(?:bao hiem that nghiep|tro cap that nghiep|bhtn)\b',q))
    if social and not unemployment:return 'social',2
    if unemployment and not social:return 'unemployment',20
    return None


def detect_domain(question,exclude=()):
    normalized=fold(question)
    if clearly_nonlegal(question): return 'out_of_scope'
    matches=[]
    for domain in DOMAINS[:-2]:
        if domain.key in exclude: continue
        lengths=[len(fold(term))+(30 if fold(term) in {'bhxh','bhtn','pccc','bhyt','fdi','ppp'} else 0)
                 for term in domain.terms+DOMAIN_ALIASES.get(domain.key,())
                 if re.search(r'(?<!\w)'+re.escape(fold(term))+
                              (r'(?!\s+ty\b)' if fold(term) in {'thi cong','no cong','tai san cong'} else '')+r'(?!\w)',normalized)]
        if lengths: matches.append((max(lengths),domain.key))
    if matches: return max(matches,key=lambda item:item[0])[1]
    for domain in (BY_KEY['commerce'],BY_KEY['business']):
        if any(re.search(r'(?<!\w)'+re.escape(fold(term))+r'(?!\w)',normalized) for term in domain.terms+DOMAIN_ALIASES.get(domain.key,())): return domain.key
    return 'out_of_scope'


def domain_coverage(records):
    topic_counts={}; subjects={}; supplements={}
    for row in records:
        if row.get('doc_type')!='law' or row.get('metadata',{}).get('retrieval_status')=='superseded_extraction': continue
        metadata=row.get('metadata',{})
        if row.get('source')=='official_gazette_law':
            key=metadata.get('enterprise_domain')
            supplements[key]=supplements.get(key,0)+1
        try: topic=int(metadata.get('topic_number'))
        except (TypeError,ValueError): continue
        topic_counts[topic]=topic_counts.get(topic,0)+1
        subject=metadata.get('subject_title_vi') or metadata.get('subject_title') or ''
        subjects.setdefault(topic,set()).add(subject)
    result=[]
    for domain in DOMAINS:
        names=sorted({name for topic in domain.topics for name in subjects.get(topic,set()) if name})
        required_match=not domain.required_subjects or any(
            fold(required) in fold(name) for required in domain.required_subjects for name in names)
        count=sum(topic_counts.get(topic,0) for topic in domain.topics)
        available=bool(count) and required_match
        note=domain.note
        if domain.key in supplements:
            note=f"Đã bổ sung {supplements[domain.key]} điều từ văn bản nền Công báo. Chưa xác minh đầy đủ sửa đổi, văn bản hướng dẫn và hiệu lực theo thời điểm áp dụng."
        result.append({'key':domain.key,'label':domain.label,'topic_numbers':list(domain.topics),
                       'record_count':count,'source_subjects':names,'required_subjects':list(domain.required_subjects),
                       'available':available,'status':'partial' if available else 'missing',
                       'legal_completeness_verified':False,
                       'note':note or ('Chưa có đề mục chuyên ngành trong dữ liệu đang phục vụ.' if not available else 'Có dữ liệu nền; chưa rà soát đầy đủ văn bản hướng dẫn, sửa đổi và hiệu lực theo thời điểm.')})
    return result
