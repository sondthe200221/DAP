"""Authenticated v2 APIs for conversations, private uploads and publication review."""
import asyncio
import hashlib
import json
import os
import logging
import traceback
from datetime import datetime
from uuid import UUID,uuid4
from fastapi import APIRouter,Depends,HTTPException,Request,Response,UploadFile,File,Form,BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field
from psycopg.types.json import Jsonb
from .database import connect,audit
from .identity import current_user,login,create_user
from .conversation import ConversationService,conversation_for
from .ingestion import new_upload,MAX_BYTES,COLLECTION
from .object_store import ObjectStore
from .qdrant_bge import client
from qdrant_client import models
from .space_rpc import CloudCapacityError

class Credentials(BaseModel):
    username:str=Field(min_length=3,max_length=80)
    password:str=Field(min_length=1,max_length=300)
class NewConversation(BaseModel):title:str=Field(default='Cuộc trao đổi mới',max_length=200)
class Turn(BaseModel):
    message:str=Field(min_length=1,max_length=6000)
    request_id:UUID=Field(default_factory=uuid4)
class RetrievalProbe(BaseModel):
    query:str=Field(min_length=1,max_length=3000)
    top_k:int=Field(default=5,ge=1,le=20)
    filters:dict=Field(default_factory=dict)
class Publication(BaseModel):
    title:str=Field(min_length=3,max_length=400)
    number:str=Field(min_length=1,max_length=100)
    source_url:str=Field(min_length=8,max_length=1500)
    publication_date:str
    legal_status_note:str=Field(min_length=10,max_length=1500)
    extraction_checked:bool

def router(engine):
    r=APIRouter(prefix='/api/v2')
    def check_origin(request:Request):
        origin=request.headers.get('origin')
        allowed=set(os.environ.get('VIETLEGAL_PUBLIC_ORIGINS','http://127.0.0.1:5273,http://localhost:5273').split(','))
        if request.method not in {'GET','HEAD','OPTIONS'} and origin and origin not in allowed:
            raise HTTPException(403,'Nguồn gửi yêu cầu không được phép.')
    def user(request:Request):
        check_origin(request)
        return current_user(request)
    def authentication_budget(request:Request,username:str):
        # Shared across API workers; never trust a client-controlled Forwarded IP.
        address=request.client.host if request.client else 'unknown'
        keys=['ip:'+address,'account:'+username.lower()]
        with connect() as db:
            for raw in keys:
                key=hashlib.sha256(raw.encode()).hexdigest()
                row=db.execute("""INSERT INTO vl_rate_limits(key,window_start,attempts) VALUES (%s,now(),1)
                  ON CONFLICT(key) DO UPDATE SET
                    attempts=CASE WHEN vl_rate_limits.window_start < now()-interval '15 minutes' THEN 1 ELSE vl_rate_limits.attempts+1 END,
                    window_start=CASE WHEN vl_rate_limits.window_start < now()-interval '15 minutes' THEN now() ELSE vl_rate_limits.window_start END
                  RETURNING attempts""",(key,)).fetchone()
                if row['attempts']>(100 if raw.startswith('ip:') else 20):
                    # Commit the counter even when the caller receives HTTP 429.
                    db.commit()
                    raise HTTPException(429,'Đã thử đăng nhập nhiều lần. Vui lòng đợi 15 phút.',headers={'Retry-After':'900'})
    @r.post('/auth/login')
    def signin(value:Credentials,response:Response,request:Request):
        check_origin(request);authentication_budget(request,value.username)
        token,profile=login(value.username,value.password)
        response.set_cookie('vl_session',token,httponly=True,samesite='strict',
                            secure=os.environ.get('VIETLEGAL_COOKIE_SECURE')=='true',max_age=7*86400,path='/')
        return profile
    @r.post('/auth/register')
    def register(value:Credentials,request:Request):
        check_origin(request)
        if os.environ.get('VIETLEGAL_ALLOW_REGISTRATION')!='true':raise HTTPException(403,'Liên hệ quản trị viên để tạo tài khoản.')
        try:return create_user(value.username,value.password)
        except ValueError as e:raise HTTPException(422,str(e))
        except Exception:raise HTTPException(409,'Không tạo được tài khoản. Tên có thể đã được sử dụng.')
    @r.get('/auth/me')
    def me(u=Depends(user)):return u
    @r.post('/admin/retrieval-check')
    def retrieval_check(value:RetrievalProbe,u=Depends(user)):
        if u['role']!='admin':raise HTTPException(403,'Cần quyền quản trị.')
        return engine().answer(value.query,value.top_k,value.filters,retrieve_only=True)
    @r.post('/auth/logout')
    def logout(request:Request,response:Response,u=Depends(user)):
        token=request.cookies.get('vl_session') or request.headers.get('authorization','')[7:]
        with connect() as db:db.execute('DELETE FROM vl_sessions WHERE token_hash=%s',(hashlib.sha256(token.encode()).hexdigest(),))
        response.delete_cookie('vl_session',path='/');return {'ok':True}
    @r.get('/conversations')
    def listing(u=Depends(user)):
        with connect() as db:return db.execute('SELECT id,title,updated_at FROM vl_conversations WHERE user_id=%s ORDER BY updated_at DESC LIMIT 100',(u['id'],)).fetchall()
    @r.post('/conversations')
    def create(value:NewConversation,u=Depends(user)):
        with connect() as db:return db.execute('INSERT INTO vl_conversations(id,user_id,title) VALUES (%s,%s,%s) RETURNING id,title',
                                               (uuid4(),u['id'],value.title)).fetchone()
    @r.get('/conversations/{cid}')
    def detail(cid:UUID,u=Depends(user)):
        with connect() as db:
            try:conv=conversation_for(u,cid,db)
            except PermissionError:raise HTTPException(404,'Không tìm thấy hội thoại.')
            messages=db.execute('SELECT id,role,content,detail,created_at FROM vl_messages WHERE conversation_id=%s ORDER BY created_at,id',(cid,)).fetchall()
        return {**conv,'messages':messages}
    @r.post('/conversations/{cid}/messages')
    def turn(cid:UUID,value:Turn,u=Depends(user)):
        try:return ConversationService(engine()).answer(u,cid,value.message,str(value.request_id))
        except PermissionError:raise HTTPException(404,'Không tìm thấy hội thoại.')
        except CloudCapacityError as error:raise HTTPException(503,str(error),headers={'Retry-After':'60'})
        except ValueError as error:
            locations=[list(e['loc']) for e in error.errors(include_input=False)] if hasattr(error,'errors') else []
            frame=traceback.extract_tb(error.__traceback__)[-1]
            logging.warning('Conversation turn rejected: type=%s fields=%s origin=%s:%s',type(error).__name__,locations,frame.name,frame.lineno)
            raise HTTPException(422,'Chưa xử lý được lượt hỏi: hội thoại đang bận hoặc đầu ra mô hình chưa hợp lệ. Có thể thử lại.')
        except Exception:raise HTTPException(503,'Dịch vụ xử lý đang không sẵn sàng. Hội thoại và tài liệu đã lưu được giữ lại.')
    @r.post('/conversations/{cid}/stream')
    async def stream(cid:UUID,value:Turn,u=Depends(user)):
        with connect() as db:
            try:conversation_for(u,cid,db)
            except PermissionError:raise HTTPException(404,'Không tìm thấy hội thoại.')
        p=engine()
        async def events():
            queue=asyncio.Queue();loop=asyncio.get_running_loop()
            def progress(v):loop.call_soon_threadsafe(queue.put_nowait,v)
            task=asyncio.create_task(asyncio.to_thread(ConversationService(p).answer,u,cid,value.message,str(value.request_id),progress))
            def pack(event,data):return f'event: {event}\ndata: {json.dumps(data,ensure_ascii=False,default=str)}\n\n'
            try:
                while not task.done() or not queue.empty():
                    try:yield pack('status',await asyncio.wait_for(queue.get(),timeout=.5))
                    except asyncio.TimeoutError:yield ': keepalive\n\n'
                yield pack('result',await task);yield pack('done',{'ok':True})
            except CloudCapacityError as error:yield pack('error',{'message':str(error)})
            except Exception:yield pack('error',{'message':'Chưa hoàn tất xử lý. Dữ liệu đã lưu được giữ lại; vui lòng thử lại.'})
            finally:
                # Model requests are bounded. A disconnected client does not discard a durable turn.
                if not task.done():task.add_done_callback(lambda t:t.exception() if not t.cancelled() else None)
        return StreamingResponse(events(),media_type='text/event-stream',headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})
    @r.post('/uploads')
    async def upload(background_tasks:BackgroundTasks,file:UploadFile=File(...),conversation_id:str|None=Form(None),scope:str=Form('private'),u=Depends(user)):
        data=await file.read(MAX_BYTES+1)
        try:uid=new_upload(u,UUID(conversation_id) if conversation_id else None,file.filename or 'document',data,scope)
        except PermissionError as e:raise HTTPException(403,str(e))
        except ValueError as e:raise HTTPException(422,str(e))
        if hasattr(engine(),'wake_worker'):background_tasks.add_task(engine().wake_worker)
        return {'id':uid,'state':'queued'}
    @r.get('/uploads')
    def uploads(conversation_id:UUID|None=None,u=Depends(user)):
        with connect() as db:
            return db.execute("""SELECT id,filename,scope,state,error,attempts,created_at,
                    metadata - 'text' AS metadata FROM vl_uploads WHERE state<>'deleted' AND
                    (user_id=%s OR (scope='shared' AND (state='ready' OR %s='admin')))
                    AND (%s::uuid IS NULL OR conversation_id=%s OR scope='shared') ORDER BY created_at DESC LIMIT 100""",
                    (u['id'],u['role'],conversation_id,conversation_id)).fetchall()
    def authorized_upload(uid,u,db):
        row=db.execute("SELECT * FROM vl_uploads WHERE id=%s AND state<>'deleted' AND (user_id=%s OR (scope='shared' AND (%s='admin' OR state='ready')))",
                       (uid,u['id'],u['role'])).fetchone()
        if not row:raise HTTPException(404,'Không tìm thấy tài liệu.')
        return row
    @r.get('/uploads/{uid}/text')
    def upload_text(uid:UUID,u=Depends(user)):
        with connect() as db:row=authorized_upload(uid,u,db)
        return {'id':uid,'filename':row['filename'],'state':row['state'],'text':row['metadata'].get('text',''),
                'metadata':{k:v for k,v in row['metadata'].items() if k!='text'}}
    @r.get('/uploads/{uid}/file')
    def download(uid:UUID,u=Depends(user)):
        with connect() as db:row=authorized_upload(uid,u,db)
        data=ObjectStore().get(row['object_key'])
        return Response(content=data,media_type='application/octet-stream',headers={'Content-Disposition':'attachment; filename="document'+os.path.splitext(row['filename'])[1]+'"','Cache-Control':'private, no-store'})
    @r.post('/uploads/{uid}/retry')
    def retry(uid:UUID,background_tasks:BackgroundTasks,u=Depends(user)):
        with connect() as db:
            row=authorized_upload(uid,u,db)
            if row['user_id']!=u['id'] and u['role']!='admin':raise HTTPException(403,'Không được sửa tài liệu này.')
            if row['state']!='failed':raise HTTPException(409,'Chỉ thử lại tài liệu xử lý lỗi.')
            db.execute("UPDATE vl_uploads SET state='queued',attempts=0,error=NULL WHERE id=%s",(uid,))
        if hasattr(engine(),'wake_worker'):background_tasks.add_task(engine().wake_worker)
        return {'state':'queued'}
    @r.post('/uploads/{uid}/publish')
    def publish(uid:UUID,value:Publication,u=Depends(user)):
        if u['role']!='admin':raise HTTPException(403,'Cần quyền quản trị.')
        if not value.extraction_checked:raise HTTPException(422,'Cần kiểm tra nội dung trích xuất trước khi công bố.')
        from datetime import date
        from urllib.parse import urlparse
        try:date.fromisoformat(value.publication_date)
        except ValueError:raise HTTPException(422,'Ngày không hợp lệ.')
        if urlparse(value.source_url).scheme!='https':raise HTTPException(422,'Cần URL nguồn HTTPS.')
        with connect() as db:
            row=authorized_upload(uid,u,db)
            if row['scope']!='shared' or row['state']!='review':raise HTTPException(409,'Tài liệu chưa ở trạng thái chờ duyệt.')
            metadata={**row['metadata'],**value.model_dump(),'reviewed_by':str(u['id']),'reviewed_at':datetime.now().isoformat()}
            db.execute("UPDATE vl_uploads SET state='ready',metadata=%s,updated_at=now() WHERE id=%s",(Jsonb(metadata),uid))
        audit(u['id'],'upload_published',{'id':str(uid),'number':value.number});return {'state':'ready'}
    @r.post('/uploads/{uid}/delete')
    def delete(uid:UUID,background_tasks:BackgroundTasks,u=Depends(user)):
        with connect() as db:
            row=authorized_upload(uid,u,db)
            if row['user_id']!=u['id'] and u['role']!='admin':raise HTTPException(403,'Không được xóa tài liệu này.')
            db.execute("UPDATE vl_uploads SET state='deleted',updated_at=now() WHERE id=%s",(uid,))
        # Access is removed now; the durable worker cleans objects/vectors after
        # any in-flight embedding lease ends, and retries on service failure.
        audit(u['id'],'upload_deleted',{'id':str(uid)})
        if hasattr(engine(),'wake_worker'):background_tasks.add_task(engine().wake_worker)
        return {'state':'deleted'}
    return r
