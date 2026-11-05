"""Real HTTP acceptance: database sources, multi-turn chat and upload lifecycle."""
import argparse
import json
from pathlib import Path
import sys
import time
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def check(base,output):
    root=Path(__file__).resolve().parents[1]
    credentials=json.loads((root/'data/runtime/demo-access.json').read_text())
    results=[]
    def record(name,passed,**detail):
        row={'name':name,'passed':bool(passed),**detail};results.append(row)
        output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps({'checks':results},ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(row,ensure_ascii=True),flush=True)
        if not passed:raise AssertionError(name)
    with httpx.Client(base_url=base,timeout=300,trust_env=False) as c:
        status=c.get('/api/v1/legal/status');status.raise_for_status();s=status.json()
        record('database_runtime',s['record_count']==70428 and s['searchable_record_count']==70417 and s['semantic_index']['storage']=='qdrant')
        scopes=c.get('/api/v1/legal/mix/scopes');scopes.raise_for_status();record('mix_scopes',len(scopes.json()['scopes'])==4)
        r=c.post('/api/v2/auth/login',json=credentials);r.raise_for_status()
        r=c.post('/api/v2/conversations',json={'title':'Kiểm tra hội thoại và hồ sơ'});r.raise_for_status();cid=r.json()['id']
        turns=[('greeting','Chào bạn, bạn giúp được gì?'),
               ('clarify','Tôi đang phân vân chuyện công ty của tôi và công ty đối tác. Tôi chưa biết cần hỏi điều gì.'),
               ('retrieval','Tôi muốn hỏi tổng quát: cổ đông phổ thông của công ty cổ phần có những quyền gì?'),
               ('followup','Quyền đó có bao gồm quyền nhận cổ tức không?')]
        for name,text in turns:
            started=time.monotonic();r=c.post(f'/api/v2/conversations/{cid}/messages',json={'message':text})
            if r.status_code!=200:
                record(name,False,http_status=r.status_code,error=r.text[:300]);continue
            v=r.json()
            valid=True
            if name in {'retrieval','followup'}:valid=v['status'] in {'answered','partial_answer'} and bool(v.get('evidence')) and bool(v.get('query'))
            stages=[stage['stage'] for stage in v.get('retrieval_trace',{}).get('stages',[])]
            if name in {'retrieval','followup'}:valid=valid and all(stage in stages for stage in ('bm25','bge','rrf','minilm'))
            if name=='followup':valid=valid and 'cổ tức' in v.get('query','').lower()
            if name=='greeting':valid=v['status']=='conversation' and not v.get('evidence')
            if name=='clarify':valid=v['status']=='clarification' and not v.get('evidence')
            record(name,valid,status=v['status'],seconds=round(time.monotonic()-started,2),query=v.get('query'),
                answer=v['answer'],source_count=len(v.get('evidence',{})))
            if stages:record(name+'_hybrid_trace',True,stages=stages,timings_ms=v.get('timings_ms'))
        r=c.get('/api/v2/conversations/'+cid);r.raise_for_status();record('persistent_history',len(r.json()['messages'])==8)
        upload=c.post('/api/v2/uploads',data={'conversation_id':cid,'scope':'private'},files={'file':('ho-so-thu.txt',
            'Hồ sơ thử nghiệm. Nhân vật chính tên là Nguyễn Văn An. Công ty trong hồ sơ là Công ty Sao Mai. Ngày trao đổi là 04/11/2026.'.encode('utf-8'),'text/plain')})
        upload.raise_for_status();uid=upload.json()['id']
        for _ in range(120):
            rows=c.get('/api/v2/uploads',params={'conversation_id':cid}).json();row=next(r for r in rows if r['id']==uid)
            if row['state'] in {'ready','failed'}:break
            time.sleep(2)
        record('upload_indexed',row['state']=='ready',state=row['state'],error=row.get('error'))
        text=c.get(f'/api/v2/uploads/{uid}/text');text.raise_for_status();record('uploaded_text_readable','Nguyễn Văn An' in text.json()['text'])
        deleted=c.post(f'/api/v2/uploads/{uid}/delete');deleted.raise_for_status()
        record('deleted_file_inaccessible',c.get(f'/api/v2/uploads/{uid}/file').status_code==404)
    output.write_text(json.dumps({'checks':results,'all_passed':all(r['passed'] for r in results)},ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base-url',default='http://127.0.0.1:8123');p.add_argument('--output',type=Path,default=Path('reports/upgrade/runtime.json'));a=p.parse_args();check(a.base_url,a.output)
