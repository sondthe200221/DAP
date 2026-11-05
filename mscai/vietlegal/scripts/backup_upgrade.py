"""Create non-overwriting PostgreSQL/Qdrant backups. Never print connection secrets."""
import argparse
from datetime import datetime,timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import urlparse,unquote
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.qdrant_bge import client

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise SystemExit('Choose a new backup directory; existing files are never overwritten')
    a.output.mkdir(parents=True)
    load_environment();root=Path(__file__).resolve().parents[1];dsn=urlparse(os.environ['VIETLEGAL_DATABASE_URL'])
    executable=shutil.which('pg_dump') or str(root/'data/services/postgres/pgsql/bin/pg_dump.exe')
    env={**os.environ,'PGHOST':dsn.hostname,'PGPORT':str(dsn.port or 5432),'PGUSER':unquote(dsn.username),
         'PGPASSWORD':unquote(dsn.password),'PGDATABASE':dsn.path.lstrip('/')}
    if 'sslmode=require' in dsn.query:env['PGSSLMODE']='require'
    subprocess.run([executable,'--format=custom','--file',str(a.output/'postgres.dump')],env=env,check=True)
    q=client({});url=os.environ.get('VIETLEGAL_QDRANT_URL','http://127.0.0.1:6335').rstrip('/')
    headers={'api-key':os.environ['VIETLEGAL_QDRANT_API_KEY']} if os.environ.get('VIETLEGAL_QDRANT_API_KEY') else {}
    try:
        for name in ['vietlegal_bge_20261029','vietlegal_uploaded_bge_v1']:
            if not q.collection_exists(name):continue
            snapshot=q.create_snapshot(name,wait=True)
            with httpx.stream('GET',url+'/collections/'+name+'/snapshots/'+snapshot.name,headers=headers,timeout=300) as r:
                r.raise_for_status()
                with (a.output/(name+'.snapshot')).open('xb') as f:
                    for block in r.iter_bytes(1024*1024):f.write(block)
    finally:q.close()
    def digest(path):
        h=sha256()
        with path.open('rb') as f:
            for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
        return h.hexdigest()
    manifest={'created_at':datetime.now(timezone.utc).isoformat(),'files':{f.name:digest(f) for f in a.output.iterdir() if f.is_file()},
              'objects':'Back up the private object bucket separately; database dumps contain user conversations.'}
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print('Backup saved:',a.output)
