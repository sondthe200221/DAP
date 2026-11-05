"""Live negative controls and synthetic evidence-review boundaries; not legal gold."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import httpx
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.conversation import ConversationService,Draft

if __name__=='__main__':
    load_environment();root=Path(__file__).resolve().parents[1];results=[]
    def check(name,passed,**details):
        results.append({'name':name,'passed':bool(passed),**details})
        (root/'reports/upgrade/answer-boundaries.json').write_text(json.dumps({'checks':results,'all_passed':all(r['passed'] for r in results)},ensure_ascii=False,indent=2),encoding='utf-8')
        print(name,bool(passed),flush=True)
    with httpx.Client(base_url='http://127.0.0.1:8123',trust_env=False,timeout=240) as client:
        client.post('/api/v2/auth/login',json=json.loads((root/'data/runtime/demo-access.json').read_text())).raise_for_status()
        for name,question,status in [('missing_precedent','Tra cứu Án lệ 99/2099/AL','no_evidence'),
                                     ('nonlegal','Viết giúp tôi một bài thơ về bầu trời.','out_of_scope')]:
            c=client.post('/api/v2/conversations',json={'title':'Kiểm tra giới hạn câu trả lời'});c.raise_for_status()
            r=client.post('/api/v2/conversations/'+c.json()['id']+'/messages',json={'message':question});r.raise_for_status();v=r.json()
            check(name,v['status']==status and not v['evidence'],status=v['status'])
    service=ConversationService(SimpleNamespace(config=yaml.safe_load((root/'config.upgrade.yaml').read_text())))
    scenarios=[
      ('irrelevant_source','law','Trong tài liệu thử này, điều khoản chỉ quy định nơi tiếp nhận hồ sơ là bộ phận tiếp nhận.',
       'Doanh nghiệp được miễn mọi loại thuế.','Doanh nghiệp được miễn mọi loại thuế không?',False),
      ('case_file_is_not_law','case_document','Tôi tin rằng công ty được miễn mọi loại thuế.',
       'Công ty được miễn mọi loại thuế.','Công ty có được miễn mọi loại thuế không?',False),
      ('case_fact_can_be_reported','case_document','Hồ sơ thử nghiệm ghi tên người ký là Nguyễn Văn An.',
       'Hồ sơ bạn cung cấp ghi tên người ký là Nguyễn Văn An.','Trong hồ sơ, ai là người ký?',True)]
    for name,kind,text,claim,question,supported in scenarios:
        evidence={'E1':{'source':kind,'article_title':'Nguồn tổng hợp chỉ dùng kiểm thử, không phải văn bản pháp luật thật','excerpt':text}}
        review=service.judge(Draft(claims=[{'id':1,'text':claim,'source_ids':['E1']}],clarification=''),evidence,question)
        check(name,(review.claims[0].label=='supported')==supported,label=review.claims[0].label,reason=review.claims[0].reason)
    if not all(r['passed'] for r in results):raise SystemExit(1)
