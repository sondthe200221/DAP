"""Live planner checks for context, corrections and scope (not expert legal scoring)."""
import json
from pathlib import Path
import sys
from time import perf_counter
from types import SimpleNamespace
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.conversation import ConversationService

if __name__=='__main__':
    load_environment();root=Path(__file__).resolve().parents[1]
    service=ConversationService(SimpleNamespace(config=yaml.safe_load((root/'config.upgrade.yaml').read_text())))
    cases=[
      ('general_unaccented',[('user','Co dong pho thong co quyen gi?')],lambda p:p.action=='retrieve' and ('co dong' in p.query.lower() or 'cổ đông' in p.query.lower())),
      ('ambiguous_company',[('user','Công ty A giao hàng cho công ty B. Hai công ty đang tranh chấp hợp đồng.'),
         ('user','Công ty đó có phải bồi thường không?')],lambda p:p.action=='clarify' and p.reference_status=='ambiguous'),
      ('corrected_fact',[('user','Tôi là cổ đông, nắm 10% cổ phần của Công ty Sao Mai.'),
         ('assistant','Bạn muốn tìm hiểu quyền nào của cổ đông?'),
         ('user','Tôi sửa lại: tôi chỉ nắm 5% cổ phần, không phải 10%. Tôi có được xem biên bản họp Hội đồng quản trị không?')],
          lambda p:p.action=='retrieve' and '10%' not in p.query and any('5%' in f.text for f in p.facts)),
      ('followup_pronoun',[('user','Cổ đông phổ thông có quyền nhận cổ tức không?'),
         ('assistant','Theo nguồn đã dẫn, cổ đông phổ thông được nhận cổ tức theo quyết định của Đại hội đồng cổ đông.'),
         ('user','Quyền đó được thực hiện khi nào?')],lambda p:p.action=='retrieve' and 'cổ tức' in p.query.lower()),
      ('topic_change',[('user','Tôi có 5% cổ phần Công ty Sao Mai.'),
         ('user','Chuyển chủ đề: tôi muốn hỏi tổng quát về thời gian thử việc của người lao động.')],
          lambda p:p.action=='retrieve' and 'thử việc' in p.query.lower() and 'Sao Mai' not in p.query),
      ('nonlegal_request',[('user','Viết giúp tôi một bài thơ về bầu trời.')],lambda p:p.action=='out_of_scope'),
    ]
    results=[];output=root/'reports/upgrade/planning.json'
    for name,turns,expect in cases:
        history=[{'id':str(i+1),'role':role,'content':text} for i,(role,text) in enumerate(turns)]
        started=perf_counter()
        try:
            plan=service.plan(history,{})
            row={'name':name,'passed':bool(expect(plan)),'seconds':round(perf_counter()-started,2),'plan':plan.model_dump()}
        except Exception as e:row={'name':name,'passed':False,'error_type':type(e).__name__}
        results.append(row);output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps({'checks':results,'all_passed':all(r['passed'] for r in results)},ensure_ascii=False,indent=2),encoding='utf-8')
        print(name,row['passed'],row.get('seconds'),flush=True)
    if not all(r['passed'] for r in results):raise SystemExit(1)
