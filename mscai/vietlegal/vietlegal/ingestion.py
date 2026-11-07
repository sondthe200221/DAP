"""Durable upload queue; shared publication is explicit, private files stay conversation-scoped."""
import hashlib
import io
import json
from pathlib import Path
from uuid import UUID,uuid4,uuid5,NAMESPACE_URL
import zipfile
from psycopg.types.json import Jsonb
from qdrant_client import models
from tokenizers import Tokenizer
from .database import connect,audit
from .object_store import ObjectStore
from .qdrant_bge import client
from .bge import BgeEncoder,verified_bge
from .cpu_dense import passage_spans
from .ingestion_identity import normalize_text,content_hash,ensure_profile

COLLECTION='vietlegal_uploaded_bge_v1'
MAX_BYTES=25*1024*1024

def new_upload(user,conversation_id,filename,data,scope='private'):
    if scope not in {'private','shared'}:raise ValueError('Phạm vi tài liệu không hợp lệ.')
    if scope=='shared' and user['role']!='admin':raise PermissionError('Chỉ quản trị viên được thêm văn bản chung.')
    if scope=='shared':conversation_id=None
    if not data or len(data)>MAX_BYTES:raise ValueError('Tệp phải có nội dung và không quá 25 MiB.')
    suffix=Path(filename).suffix.lower()
    if suffix not in {'.pdf','.docx','.txt'}:raise ValueError('Hỗ trợ PDF, DOCX và TXT.')
    digest=hashlib.sha256(data).hexdigest()
    with connect() as db:
        operation_key=hashlib.sha256(f'{user["id"]}:{scope}:{conversation_id}:{digest}'.encode()).hexdigest()
        db.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(operation_key,))
        if scope=='private':
            if not conversation_id or not db.execute('SELECT id FROM vl_conversations WHERE id=%s AND user_id=%s',
                                                     (conversation_id,user['id'])).fetchone():
                raise PermissionError('Không tìm thấy cuộc hội thoại của bạn.')
        duplicate=db.execute("SELECT id FROM vl_uploads WHERE user_id=%s AND scope=%s AND sha256=%s AND conversation_id IS NOT DISTINCT FROM %s AND state<>'deleted'",
                             (user['id'],scope,digest,conversation_id)).fetchone()
        if duplicate:return duplicate['id']
        uid=uuid4();key=f'{user["id"]}/{uid}{suffix}'
        ObjectStore().put(key,data)
        try:
            db.execute('INSERT INTO vl_uploads(id,user_id,conversation_id,scope,filename,object_key,sha256) VALUES (%s,%s,%s,%s,%s,%s,%s)',
                       (uid,user['id'],conversation_id,scope,Path(filename).name,key,digest))
        except Exception:
            ObjectStore().delete(key);raise
    audit(user['id'],'upload_created',{'upload_id':str(uid),'scope':scope})
    return uid

def extract(filename,data):
    suffix=Path(filename).suffix.lower()
    if suffix=='.txt':text=data.decode('utf-8-sig')
    elif suffix=='.docx':
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist())>100*1024*1024:raise ValueError('DOCX giải nén vượt giới hạn.')
        from docx import Document
        d=Document(io.BytesIO(data));parts=[]
        # Preserve document order, including tables.
        from docx.table import Table
        from docx.text.paragraph import Paragraph
        for element in d.element.body:
            if element.tag.endswith('}p'):parts.append(Paragraph(element,d).text)
            elif element.tag.endswith('}tbl'):
                parts.extend(' | '.join(c.text for c in row.cells) for row in Table(element,d).rows)
        text='\n'.join(parts)
    else:
        from pypdf import PdfReader
        doc=PdfReader(io.BytesIO(data),strict=False)
        if doc.is_encrypted:raise ValueError('PDF có mật khẩu; hãy tải bản đã mở khóa.')
        if len(doc.pages)>300:raise ValueError('Tối đa 300 trang trong một tệp.')
        pages=[page.extract_text() or '' for page in doc.pages]
        if any(len(t.strip())<20 for t in pages):
            raise ValueError('needs_ocr: PDF có trang scan/không đọc đủ chữ; cần OCR và kiểm tra trước khi nhập.')
        text='\n\n'.join(pages)
    if len(text.strip())<20:raise ValueError('Không trích xuất đủ nội dung để tạo chỉ mục.')
    if len(text)>2_000_000:raise ValueError('Nội dung vượt 2 triệu ký tự; hãy tách tài liệu.')
    return text

def process_one(config):
    with connect() as db:
        db.execute("""UPDATE vl_uploads SET state='failed',lease_until=NULL,
          error='Worker đã dừng nhiều lần; hãy thử xử lý lại.',updated_at=now()
          WHERE state='processing' AND lease_until<now() AND attempts>=3""")
        job=db.execute("""SELECT * FROM vl_uploads WHERE
             (state='queued' OR (state='processing' AND lease_until<now())) AND attempts<3
             ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1""").fetchone()
        if not job:return False
        lease=uuid4()
        db.execute("UPDATE vl_uploads SET state='processing',attempts=attempts+1,lease_until=now()+interval '10 minutes',lease_token=%s,error=NULL WHERE id=%s",(lease,job['id']))
    q=client(config['retrieval']['cpu_dense'])
    try:
        raw=ObjectStore().get(job['object_key'])
        if hashlib.sha256(raw).hexdigest()!=job['sha256']:raise ValueError('Tệp tải lên đã thay đổi.')
        text=normalize_text(extract(job['filename'],raw))
        fingerprint=ensure_profile(q,COLLECTION,config)
        tok=Tokenizer.from_file(str(Path(config['retrieval']['cpu_dense']['model_path'])/'tokenizer.json'))
        spans=list(passage_spans(text,tok,256,32))
        artifact=verified_bge(config['retrieval']['cpu_dense']['model_path'])
        model=BgeEncoder(artifact,config['retrieval']['cpu_dense'].get('base_url','http://127.0.0.1:11434'))
        embedded=0;reused=0
        for first in range(0,len(spans),8):
            with connect() as db:
                state=db.execute('SELECT state,lease_token FROM vl_uploads WHERE id=%s',(job['id'],)).fetchone()
                if not state or state['state']!='processing' or state['lease_token']!=lease:return True
                db.execute("UPDATE vl_uploads SET lease_until=now()+interval '10 minutes' WHERE id=%s AND lease_token=%s",(job['id'],lease))
            batch=spans[first:first+8];hashes=[content_hash(text[a:b]) for a,b in batch]
            with connect() as db:
                cache=db.execute("""SELECT DISTINCT ON (c.chunk_hash) c.chunk_hash,c.upload_id,c.ordinal
                  FROM vl_upload_chunks c JOIN vl_uploads u ON u.id=c.upload_id
                  WHERE c.chunk_hash=ANY(%s) AND c.index_fingerprint=%s AND u.state IN ('ready','review')
                    AND u.scope=%s AND (u.scope='shared' OR (u.user_id=%s AND u.conversation_id IS NOT DISTINCT FROM %s))
                  ORDER BY c.chunk_hash,u.created_at,c.ordinal""",(hashes,fingerprint,job['scope'],job['user_id'],job['conversation_id'])).fetchall()
            cached_ids={str(uuid5(NAMESPACE_URL,f'{r["upload_id"]}:{r["ordinal"]}')):r['chunk_hash'] for r in cache}
            cached={}
            if cached_ids:
                for hit in q.retrieve(COLLECTION,list(cached_ids),with_vectors=True):
                    if hit.payload.get('index_fingerprint')==fingerprint and hit.payload.get('chunk_hash')==cached_ids[str(hit.id)]:
                        cached[cached_ids[str(hit.id)]]=hit.vector
            vectors=[cached.get(h) for h in hashes];missing=[i for i,v in enumerate(vectors) if v is None]
            fresh=list(model.embed([text[batch[i][0]:batch[i][1]] for i in missing],batch_size=8)) if missing else []
            for i,v in zip(missing,fresh):vectors[i]=v.tolist()
            embedded+=len(missing);reused+=len(batch)-len(missing)
            points=[]
            for j,((a,b),v) in enumerate(zip(batch,vectors)):
                idx=first+j;points.append(models.PointStruct(id=str(uuid5(NAMESPACE_URL,f'{job["id"]}:{idx}')),vector=v,
                    payload={'upload_id':str(job['id']),'ordinal':idx,'start':a,'end':b,'embedding_revision':artifact['revision'],
                             'chunk_hash':hashes[j],'index_fingerprint':fingerprint}))
            q.upsert(COLLECTION,points,wait=True)
        count=q.count(COLLECTION,exact=True,count_filter=models.Filter(must=[
            models.FieldCondition(key='upload_id',match=models.MatchValue(value=str(job['id']))),
            models.FieldCondition(key='index_fingerprint',match=models.MatchValue(value=fingerprint))])).count
        if count!=len(spans):raise ValueError('Candidate vector count mismatch; source not activated')
        with connect() as db:
            current=db.execute('SELECT state,lease_token FROM vl_uploads WHERE id=%s FOR UPDATE',(job['id'],)).fetchone()
            if not current or current['state']!='processing' or current['lease_token']!=lease:return True
            db.execute('DELETE FROM vl_upload_chunks WHERE upload_id=%s',(job['id'],))
            with db.cursor() as cur:
                cur.executemany('INSERT INTO vl_upload_chunks(upload_id,ordinal,text,start_offset,end_offset,chunk_hash,index_fingerprint) VALUES (%s,%s,%s,%s,%s,%s,%s)',
                                [(job['id'],i,text[a:b],a,b,content_hash(text[a:b]),fingerprint) for i,(a,b) in enumerate(spans)])
            metadata={'text':text,'characters':len(text),'chunks':len(spans),'embedding_revision':artifact['revision'],
                      'legal_validity_certified':False,'extraction_review_required':True,
                      'content_hash':content_hash(text),'index_fingerprint':fingerprint,'chunks_embedded':embedded,'chunks_reused':reused}
            state='review' if job['scope']=='shared' else 'ready'
            db.execute('UPDATE vl_uploads SET state=%s,metadata=%s,lease_until=NULL,lease_token=NULL,updated_at=now() WHERE id=%s AND lease_token=%s',
                       (state,Jsonb(metadata),job['id'],lease))
        return True
    except Exception as e:
        with connect() as db:
            db.execute("UPDATE vl_uploads SET state='failed',error=%s,lease_until=NULL,lease_token=NULL,updated_at=now() WHERE id=%s AND state='processing' AND lease_token=%s",
                       (str(e)[:700],job['id'],lease))
        return True
    finally:
        q.close()
        # A deletion during embedding is cleaned only after this worker stops writing.
        with connect() as db:
            db.execute("UPDATE vl_uploads SET lease_until=NULL,lease_token=NULL WHERE id=%s AND state='deleted' AND lease_token=%s",(job['id'],lease))

def cleanup_one(config):
    """Retry object/vector cleanup durably; private text removal is idempotent."""
    with connect() as db:
        job=db.execute("""SELECT * FROM vl_uploads WHERE state='deleted'
          AND NOT coalesce((metadata->>'cleanup_completed')::boolean,false)
          AND (lease_until IS NULL OR lease_until<now())
          ORDER BY updated_at FOR UPDATE SKIP LOCKED LIMIT 1""").fetchone()
        if not job:return False
        db.execute("UPDATE vl_uploads SET lease_until=now()+interval '2 minutes' WHERE id=%s",(job['id'],))
    q=client(config['retrieval']['cpu_dense'])
    try:
        if q.collection_exists(COLLECTION):
            q.delete(COLLECTION,models.FilterSelector(filter=models.Filter(must=[
                models.FieldCondition(key='upload_id',match=models.MatchValue(value=str(job['id'])))])),wait=True)
        ObjectStore().delete(job['object_key'])
        with connect() as db:
            db.execute('DELETE FROM vl_upload_chunks WHERE upload_id=%s',(job['id'],))
            db.execute("""UPDATE vl_uploads SET metadata=(metadata-'text'-'cleanup_error') || '{"cleanup_completed":true}'::jsonb,
                lease_until=NULL,updated_at=now() WHERE id=%s AND state='deleted'""",(job['id'],))
    except Exception as error:
        with connect() as db:
            db.execute("UPDATE vl_uploads SET metadata=jsonb_set(metadata,'{cleanup_error}',%s) WHERE id=%s",
                       (Jsonb(type(error).__name__),job['id']))
    finally:q.close()
    return True

def search_uploads(config,user,conversation_id,vector,k=5):
    with connect() as db:
        rows=db.execute("SELECT id,scope,filename,metadata FROM vl_uploads WHERE state='ready' AND (scope='shared' OR (scope='private' AND user_id=%s AND conversation_id=%s)) ORDER BY created_at,id",
                        (user['id'],conversation_id)).fetchall()
    if not rows:return []
    unique=[];seen=set()
    for row in rows:
        key=row['metadata'].get('content_hash') if row['scope']=='private' else None
        if key and key in seen:continue
        if key:seen.add(key)
        unique.append(row)
    rows=unique
    by={str(r['id']):r for r in rows};q=client(config['retrieval']['cpu_dense'])
    try:
        if not q.collection_exists(COLLECTION):return []
        fingerprint=ensure_profile(q,COLLECTION,config)
        revision=verified_bge(config['retrieval']['cpu_dense']['model_path'])['revision']
        by={uid:r for uid,r in by.items() if r['metadata'].get('index_fingerprint')==fingerprint or
            (not r['metadata'].get('index_fingerprint') and r['metadata'].get('embedding_revision')==revision)}
        if not by:return []
        current_ids=[uid for uid,r in by.items() if r['metadata'].get('index_fingerprint')==fingerprint]
        legacy_ids=[uid for uid in by if uid not in current_ids]
        branches=[]
        for ids,key,value in ((current_ids,'index_fingerprint',fingerprint),(legacy_ids,'embedding_revision',revision)):
            if ids:branches.append(models.Filter(must=[models.FieldCondition(key='upload_id',match=models.MatchAny(any=ids)),
                                                       models.FieldCondition(key=key,match=models.MatchValue(value=value))]))
        # A callable delays embedding until there are authorized, compatible uploads.
        if callable(vector):vector=vector()
        hits=q.query_points_groups(COLLECTION,query=vector.tolist(),group_by='upload_id',group_size=1,limit=k,
            query_filter=models.Filter(should=branches),
            search_params=models.SearchParams(exact=True)).groups
        result=[]
        # Revalidate authoritative permissions/state after search, including concurrent deletion.
        with connect() as db:
            for group in hits:
                uid=str(group.id)
                row=db.execute("SELECT * FROM vl_uploads WHERE id=%s AND state='ready' AND (scope='shared' OR (user_id=%s AND conversation_id=%s))",
                               (uid,user['id'],conversation_id)).fetchone()
                if not row or (row['metadata'].get('index_fingerprint')!=fingerprint and
                    not (not row['metadata'].get('index_fingerprint') and row['metadata'].get('embedding_revision')==revision)):continue
                h=group.hits[0];text=row['metadata']['text']
                a,b=h.payload['start'],h.payload['end']
                if row['metadata'].get('index_fingerprint') and (h.payload.get('index_fingerprint')!=fingerprint or h.payload.get('chunk_hash')!=content_hash(text[a:b])):
                    raise ValueError('Uploaded source/vector mapping mismatch')
                result.append({'id':uid,'content':text,'article_title':row['filename'],'article':'Tài liệu người dùng',
                    'law_id':row['metadata'].get('number',''),'law_name':row['metadata'].get('title',row['filename']),
                    'source':'uploaded_law' if row['scope']=='shared' else 'case_document','doc_type':'law' if row['scope']=='shared' else 'case',
                    'source_url':f'/backend-api/api/v2/uploads/{uid}/file','score':h.score,
                    'metadata':{'private':row['scope']=='private','publication_date':row['metadata'].get('publication_date'),
                                'legal_validity_certified':False},
                    'semantic_passage':{'start':h.payload['start'],'end':h.payload['end'],'index':h.payload['ordinal']}})
        return result
    finally:q.close()
