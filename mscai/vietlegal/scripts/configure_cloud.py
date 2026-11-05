"""Collect deployment secrets locally without echoing them or writing tracked files."""
import getpass
import json
from pathlib import Path
from urllib.parse import urlparse

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]/'data/runtime';root.mkdir(parents=True,exist_ok=True)
    print('Nhap cau hinh cloud. Khong dan cac ma nay vao chat. Enter de bo qua muc chua co.')
    values={}
    for key,label,secret in [
        ('VIETLEGAL_DATABASE_URL','Supabase direct/session URI (SSL required; NOT transaction pooler :6543)',True),
        ('VIETLEGAL_QDRANT_URL','Qdrant Cloud cluster URL',False),
        ('VIETLEGAL_QDRANT_API_KEY','Qdrant database API key',True),
        ('VIETLEGAL_MODEL_URL','Model service HTTPS URL',False),
        ('VIETLEGAL_MODEL_API_KEY','Model service API key',True),
        ('VIETLEGAL_S3_ENDPOINT','Private S3 endpoint (Supabase Storage / Cloudflare R2)',False),
        ('VIETLEGAL_S3_BUCKET','Private object bucket',False),
        ('VIETLEGAL_S3_REGION','Storage region (R2: auto; Supabase: project region)',False),
        ('VIETLEGAL_S3_ACCESS_KEY','Storage S3 access key',True),
        ('VIETLEGAL_S3_SECRET_KEY','Storage S3 secret key',True),
        ('VIETLEGAL_PUBLIC_ORIGINS','Public frontend origin (HTTPS)',False),
    ]:
        value=(getpass.getpass(label+': ') if secret else input(label+': ')).strip()
        if value:values[key]=value
    for key in ('VIETLEGAL_QDRANT_URL','VIETLEGAL_MODEL_URL'):
        if key in values and urlparse(values[key]).scheme!='https':raise ValueError('Cloud services require HTTPS')
    if 'VIETLEGAL_DATABASE_URL' in values:
        db=urlparse(values['VIETLEGAL_DATABASE_URL'])
        if db.port==6543 and (db.hostname or '').endswith('.pooler.supabase.com'):
            raise ValueError('Use Supabase session pooler :5432 or direct connection; conversation locks require session affinity')
        if 'sslmode=require' not in db.query and 'sslmode=verify-full' not in db.query:
            raise ValueError('Cloud database connection requires SSL')
    values['VIETLEGAL_SERVICE_HOSTS']=','.join(urlparse(values[k]).hostname for k in ('VIETLEGAL_MODEL_URL','VIETLEGAL_QDRANT_URL') if k in values)
    values['VIETLEGAL_COOKIE_SECURE']='true'
    file=root/'cloud-config.json';file.write_text(json.dumps(values,indent=2),encoding='utf-8')
    print('Saved privately to',file)
    print('Add these entries as service secrets. The local private-config.json was not overwritten.')
