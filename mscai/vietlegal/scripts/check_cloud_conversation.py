"""Thin API in local ASGI; real Supabase/Qdrant/Storage and real HF GPU calls.

This is not a Render deployment acceptance test. It spends a bounded amount of free GPU quota.
"""
import json
import os
from pathlib import Path
import sys
import time
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    values=json.loads((ROOT/'data/runtime/cloud-private/cloud-config.json').read_text(encoding='utf-8'))
    accounts=json.loads((ROOT/'data/runtime/cloud-private/demo-accounts.json').read_text(encoding='utf-8'))
    os.environ.update({k:str(v) for k,v in values.items() if k.startswith('VIETLEGAL_')})
    os.environ['VIETLEGAL_CONFIG']=str(ROOT/'config.cloud-free.yaml')
    os.environ['VIETLEGAL_MODEL_TRACE_DIR']=str(ROOT/'data/runtime/cloud-acceptance-trace')
    from fastapi.testclient import TestClient
    from vietlegal.cloud_api import create_app
    app=create_app();checks=[]
    output=ROOT/'reports/upgrade/cloud-conversation.json'
    def require(name,passed,**detail):
        checks.append({'name':name,'passed':bool(passed),**detail})
        output.write_text(json.dumps({'checks':checks,'render_host_tested':False,
            'all_data_services_and_llm_remote':True},ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(checks[-1],ensure_ascii=True),flush=True)
        if not passed:raise AssertionError(name)
    with TestClient(app,base_url='https://cloud-test.invalid') as c:
        r=c.post('/api/v2/auth/login',json={k:accounts['demo-admin'][k] for k in ('username','password')})
        require('cloud_login',r.status_code==200)
        r=c.post('/api/v2/conversations',json={'title':'Nghiệm thu cloud có dấu và không dấu'})
        require('create_conversation',r.status_code==200);cid=r.json()['id']
        messages=[('accented','Cổ đông phổ thông của công ty cổ phần có những quyền gì?'),
                  ('unaccented_followup','Quyen do co bao gom quyen nhan co tuc khong?')]
        for name,text in messages:
            start=time.monotonic()
            r=c.post(f'/api/v2/conversations/{cid}/messages',json={'message':text,'request_id':str(uuid4())})
            require(name+'_http',r.status_code==200,http=r.status_code,seconds=round(time.monotonic()-start,2))
            result=r.json();stages=[s['stage'] for s in result.get('retrieval_trace',{}).get('stages',[])]
            evidence=result.get('evidence',{})
            require(name+'_grounded_answer',result['status'] in {'answered','partial_answer'} and bool(evidence)
                and bool(result.get('verified_claims')),status=result['status'],query=result.get('query'),
                answer=result.get('answer'),sources=[{'id':k,'law_id':v.get('law_id'),'article':v.get('article')} for k,v in evidence.items()],
                seconds=round(time.monotonic()-start,2),timings_ms=result.get('timings_ms'))
            require(name+'_hybrid_trace',all(s in stages for s in ('bm25','bge','rrf','minilm')),stages=stages)
            require(name+'_citation_integrity',all(set(claim['source_ids'])<=set(evidence) for claim in result['verified_claims']))
        history=c.get('/api/v2/conversations/'+cid)
        require('cloud_history_persistent',history.status_code==200 and len(history.json()['messages'])==4)
        text='Hồ sơ giả lập kiểm thử cloud. Bên giao hàng là Công ty Sao Mai; bên mua là Công ty Bình Minh. Không có dữ liệu khách hàng thật.'
        r=c.post('/api/v2/uploads',data={'conversation_id':cid,'scope':'private'},
                 files={'file':('ho-so-demo.txt',text.encode('utf-8'),'text/plain')})
        require('private_upload',r.status_code==200);uid=r.json()['id']
        deadline=time.monotonic()+240;row=None
        while time.monotonic()<deadline:
            listing=c.get('/api/v2/uploads',params={'conversation_id':cid});listing.raise_for_status()
            row=next(x for x in listing.json() if x['id']==uid)
            if row['state'] in {'ready','failed'}:break
            time.sleep(3)
        require('remote_worker_embedded_upload',row and row['state']=='ready',state=row['state'] if row else None)
        with TestClient(app,base_url='https://cloud-test.invalid') as other:
            other.post('/api/v2/auth/login',json={k:accounts['demo-user'][k] for k in ('username','password')}).raise_for_status()
            require('private_file_isolation',other.get('/api/v2/uploads/'+uid+'/file').status_code==404)
        r=c.post('/api/v2/uploads/'+uid+'/delete')
        require('private_delete_access_removed',r.status_code==200 and c.get('/api/v2/uploads/'+uid+'/file').status_code==404)
    output.write_text(json.dumps({'checks':checks,'passed':all(x['passed'] for x in checks),
        'render_host_tested':False,'all_data_services_and_llm_remote':True},ensure_ascii=False,indent=2),encoding='utf-8')
