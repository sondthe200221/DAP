import pytest
from vietlegal.domains import insurance_subject
from vietlegal.pipeline import Pipeline,rule_scope
from tests.test_pipeline import config

@pytest.mark.parametrize('question,expected',[
    ('Công ty phải đóng BHXH cho ai?',('social',2)),
    ('Nguoi lao dong tham gia bao hiem xa hoi tu nguyen the nao?',('social',2)),
    ('Người lao động nộp hồ sơ trợ cấp thất nghiệp ở đâu?',('unemployment',20)),
    ('Dong BHTN cho nhan vien the nao?',('unemployment',20)),
    ('Bảo hiểm xã hội khác bảo hiểm thất nghiệp thế nào?',None),
    ('Công ty đóng BHXH, BHTN bao nhiêu?',None),
    ('Doanh nghiệp dịch vụ việc làm cần giấy phép gì?',None),
    ('Thành lập công ty ABCBHXH cần gì?',None),
])
def test_explicit_insurance_intent(question,expected):
    assert insurance_subject(question)==expected

def engine():
    rows=[{'id':str(n),'law_id':'source-'+str(n),'doc_type':'law','source':'phapdien',
           'law_name':'Bảo hiểm xã hội' if n==2 else 'Việc làm','article':'Điều 1','article_title':'Đối tượng',
           'content':'Quy định bảo hiểm cho người lao động',
           'metadata':{'topic_number':n,'subject_title_vi':'Bảo hiểm xã hội' if n==2 else 'Việc làm'}} for n in (2,20)]
    p=Pipeline(rows,config());calls=[]
    p.search=lambda q,k,filters:calls.append(filters) or []
    return p,calls

def test_primary_subject_and_explicit_filters():
    p,calls=engine()
    result=p.answer('Người làm việc theo hợp đồng lao động thuộc diện đóng bảo hiểm xã hội nào?')
    assert calls[-1]['topic_number']==(2,) and result['routing_policy']=='insurance_primary_subject_social'
    p.answer('Tro cap that nghiep nop ho so o dau?')
    assert calls[-1]['topic_number']==(20,)
    p.answer('BHXH và BHTN khác nhau thế nào?')
    assert calls[-1]['topic_number']==(2,20)
    p.answer('BHXH cho lao động?',filters={'law_id':'source-20'})
    assert calls[-1]['law_id']=='source-20' and calls[-1]['topic_number']==(2,20)
    p.answer('BHXH cho lao động?',filters={'topic_number':20})
    assert calls[-1]['topic_number']==20
    assert rule_scope('Người lao động nộp hồ sơ trợ cấp thất nghiệp ở đâu?')=='social_insurance'
    assert rule_scope('Doanh nghiep dong BHTN cho nguoi lao dong the nao?')=='social_insurance'

def test_missing_primary_subject_does_not_search_other_insurance():
    p,calls=engine();p.topics={20}
    result=p.answer('Tham gia bảo hiểm xã hội tự nguyện ở đâu?')
    assert result['status']=='no_evidence' and not calls
