"""Real proxy/worker/Qdrant acceptance; only test-owned uploads are removed."""
import argparse
import json
import io
from pathlib import Path
import secrets
import sys
import time
from uuid import uuid4
import httpx
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.identity import create_user
from vietlegal.database import connect
from vietlegal.ingestion import search_uploads,COLLECTION
from vietlegal.bge import BgeEncoder,verified_bge
from vietlegal.qdrant_bge import client
from qdrant_client import models

def run(base,output):
    load_environment();root=Path(__file__).resolve().parents[1]
    config=yaml.safe_load((root/'config.upgrade.yaml').read_text())
    suffix=uuid4().hex;password=secrets.token_urlsafe(24)
    profile=create_user('upload-test-'+suffix,password)
    checked=[];owned=[];conversations=[]
    def check(name,passed,**details):
        checked.append({'name':name,'passed':bool(passed),**details})
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps({'checks':checked,'all_passed':all(c['passed'] for c in checked)},ensure_ascii=False,indent=2),encoding='utf-8')
        print(name, bool(passed),flush=True)
        if not passed:raise AssertionError(name)
    with httpx.Client(base_url=base,timeout=120,trust_env=False) as admin,httpx.Client(base_url=base,timeout=120,trust_env=False) as ordinary:
        prefix='/backend-api/api/v2'
        def post(c,path,**kw):
            r=c.post(prefix+path,**kw);r.raise_for_status();return r.json()
        def wait(c,uid,states):
            for _ in range(150):
                r=c.get(prefix+'/uploads/'+uid+'/text');r.raise_for_status();v=r.json()
                if v['state'] in states:return v
                if v['state']=='failed':raise RuntimeError('Worker failed: '+uid)
                time.sleep(2)
            raise TimeoutError(uid)
        try:
            check('ui_serves_conversation',admin.get('/vietlegal').status_code==200)
            post(admin,'/auth/login',json=json.loads((root/'data/runtime/demo-access.json').read_text()))
            post(ordinary,'/auth/login',json={'username':profile['username'],'password':password})
            check('proxy_cookie_session',ordinary.get(prefix+'/auth/me').json()['id']==str(profile['id']))
            cid=post(ordinary,'/conversations',json={'title':'Kiểm tra tải hồ sơ'})['id'];conversations.append(cid)
            data='Hồ sơ thử riêng. Công ty Sao Mai ký hợp đồng với Nguyễn Văn An ngày 04/11/2026. Khoản thanh toán ghi trong hồ sơ là 12 triệu đồng.'.encode()
            args={'data':{'scope':'private','conversation_id':cid},'files':{'file':('case-'+suffix+'.txt',data,'text/plain')}}
            uid=post(ordinary,'/uploads',**args)['id'];owned.append((ordinary,uid))
            check('duplicate_upload_is_idempotent',post(ordinary,'/uploads',**args)['id']==uid)
            ready=wait(ordinary,uid,{'ready'})
            check('worker_embeds_private_file',ready['state']=='ready' and '12 triệu' in ready['text'])
            from docx import Document
            document=Document();document.add_paragraph(data.decode('utf-8'));stream=io.BytesIO();document.save(stream)
            same=post(ordinary,'/uploads',data={'scope':'private','conversation_id':cid},
                      files={'file':('same-content-'+suffix+'.docx',stream.getvalue(),'application/vnd.openxmlformats-officedocument.wordprocessingml.document')})['id']
            owned.append((ordinary,same));same_ready=wait(ordinary,same,{'ready'})
            meta=same_ready['metadata']
            check('docx_reuses_exact_text_embedding',meta['content_hash']==ready['metadata']['content_hash'] and
                  meta['chunks_reused']==meta['chunks'] and meta['chunks_embedded']==0)
            check('admin_cannot_read_other_private_file',admin.get(prefix+'/uploads/'+uid+'/file').status_code==404)
            model=BgeEncoder(verified_bge(config['retrieval']['cpu_dense']['model_path']),config['retrieval']['cpu_dense']['base_url'])
            vector=next(model.query_embed('Công ty Sao Mai trả Nguyễn Văn An bao nhiêu?'))
            hits=search_uploads(config,profile,cid,vector)
            check('private_retrieval_scoped_to_conversation',any(r['id']==uid and r['source']=='case_document' for r in hits) and
                  not any(r['id']==uid for r in search_uploads(config,profile,uuid4(),vector)))
            with connect() as db:
                legal=db.execute("SELECT body FROM vl_records WHERE release_id='bge-20261029' AND body->>'article_title' LIKE '%Quyền của cổ đông phổ thông%' LIMIT 1").fetchone()['body']
            shared=post(admin,'/uploads',data={'scope':'shared'},files={'file':('existing-law-'+suffix+'.txt',legal['content'].encode(),'text/plain')})['id'];owned.append((admin,shared))
            wait(admin,shared,{'review'})
            check('shared_document_hidden_until_review',ordinary.get(prefix+'/uploads/'+shared+'/text').status_code==404 and
                  not any(r['id']==shared for r in search_uploads(config,profile,cid,vector)))
            value={'title':legal['article_title'],'number':legal['law_id'],'source_url':'https://phapdien.moj.gov.vn/',
                   'publication_date':'2020-06-17','legal_status_note':'Tệp kiểm tra nhập lại nguồn có sẵn; không xác nhận mới về hiệu lực.', 'extraction_checked':False}
            check('ordinary_user_cannot_publish',ordinary.post(prefix+'/uploads/'+shared+'/publish',json=value).status_code==403)
            check('publication_requires_extraction_review',admin.post(prefix+'/uploads/'+shared+'/publish',json=value).status_code==422)
            value['extraction_checked']=True;post(admin,'/uploads/'+shared+'/publish',json=value)
            vector=next(model.query_embed('Cổ đông phổ thông có quyền gì?'))
            check('published_shared_file_retrievable',any(r['id']==shared and r['source']=='uploaded_law' for r in search_uploads(config,profile,cid,vector)))
            post(ordinary,'/uploads/'+uid+'/delete',json={})
            check('deleted_source_removed_immediately',ordinary.get(prefix+'/uploads/'+uid+'/file').status_code==404 and
                  not any(r['id']==uid for r in search_uploads(config,profile,cid,vector)))
            for _ in range(90):
                with connect() as db:state=db.execute('SELECT metadata FROM vl_uploads WHERE id=%s',(uid,)).fetchone()['metadata']
                if state.get('cleanup_completed'):break
                time.sleep(2)
            q=client(config['retrieval']['cpu_dense'])
            try:
                count=q.count(COLLECTION,count_filter=models.Filter(must=[models.FieldCondition(key='upload_id',match=models.MatchValue(value=uid))]),exact=True).count
            finally:q.close()
            check('worker_purges_deleted_vectors_and_text',state.get('cleanup_completed') and 'text' not in state and count==0)
        finally:
            for c,uid in owned:
                try:c.post(prefix+'/uploads/'+uid+'/delete',json={})
                except httpx.HTTPError:pass
            # Keep creator references for audit; revoke the test account's sessions.
            with connect() as db:
                db.execute('DELETE FROM vl_sessions WHERE user_id=%s',(profile['id'],))
    print('Saved',output)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base-url',default='http://127.0.0.1:5273');p.add_argument('--output',type=Path,default=Path('reports/upgrade/uploads.json'))
    a=p.parse_args();run(a.base_url,a.output)
