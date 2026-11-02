"""Verify the live L2 decision contract through HTTP, without injecting drafts."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import httpx


def check(base,output):
    rows=[]
    cases=[('contract_accented','Mức phạt vi phạm hợp đồng thương mại tối đa là bao nhiêu?',{}),
           ('contract_unaccented','Muc phat vi pham hop dong thuong mai toi da la bao nhieu?',{}),
           ('deposit_missing_facts','Tôi có lấy lại được tiền đặt cọc không?',{}),
           ('deposit_explicit_party','Nếu bên đặt cọc từ chối giao kết, thực hiện hợp đồng thì tài sản đặt cọc thuộc về ai, trừ trường hợp có thỏa thuận khác?',{}),
           ('out_of_scope','Thời tiết Hà Nội ngày mai?',{}),
           ('no_evidence','Phạt vi phạm hợp đồng thương mại?',{'law_id':'KHONG-TON-TAI-L2'})]
    with httpx.Client(base_url=base,trust_env=False,timeout=240) as c,output.open('x',encoding='utf-8') as f:
        r=c.get('/api/v1/legal/status');r.raise_for_status();status=r.json()
        assert status['nli_enabled'] and status['nli']['policy']=='enforce'
        assert status['record_count']==70428 and status['searchable_record_count']==70417
        for name,q,filters in cases:
            start=perf_counter();r=c.post('/api/v1/legal/chat',json={'message':q,'filters':filters});r.raise_for_status()
            answer=r.json()['answer']
            if answer['status']=='answered':
                assert answer['audit']['l1']['passed'] and answer['audit']['l2']['decision']=='pass'
                assert answer['audit']['l2']['status']=='supported'
            elif name not in {'out_of_scope','no_evidence'}:
                assert answer['status'] in {'grounding_blocked','grounding_unavailable','citation_blocked'}
            if name in {'out_of_scope','no_evidence'}:
                assert answer['status']==name
            value={'id':name,'question':q,'elapsed_ms':round((perf_counter()-start)*1000,2),'answer':answer}
            rows.append(value);f.write(json.dumps(value,ensure_ascii=False)+'\n');f.flush()
            print(json.dumps({'id':name,'status':answer['status'],'elapsed_ms':value['elapsed_ms'],
                              'repair_accepted':answer['audit'].get('repair',{}).get('accepted')},ensure_ascii=False),flush=True)
        # The stream carries stages and a final audited result, never draft tokens.
        r=c.post('/api/v1/legal/chat/stream',json={'message':'Thời tiết Hà Nội ngày mai?'});r.raise_for_status()
        assert 'event: result' in r.text and 'event: done' in r.text
    summary={'status':status,'cases':len(rows),'accepted':sum(r['answer']['status']=='answered' for r in rows),
             'checks_passed':True,'sse':'passed','independent_legal_gold':False}
    output.with_suffix('.summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    if not any(r['answer']['status']=='answered' for r in rows[:2]):raise RuntimeError('No basic contract answer passed L2')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base-url',required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.parent.mkdir(parents=True,exist_ok=True);check(a.base_url,a.output)
