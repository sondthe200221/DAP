"""Restore a backup into NEW local-only targets, verify, then remove test targets."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
from urllib.parse import urlparse,unquote
import httpx
import numpy as np
import psycopg
from psycopg import sql
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.qdrant_bge import client

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--backup',type=Path,required=True);a=p.parse_args()
    load_environment();root=Path(__file__).resolve().parents[1]
    dsn=os.environ['VIETLEGAL_DATABASE_URL'];dburl=urlparse(dsn)
    qurl=os.environ.get('VIETLEGAL_QDRANT_URL','http://127.0.0.1:6335').rstrip('/')
    if dburl.hostname not in {'127.0.0.1','localhost'} or urlparse(qurl).hostname not in {'127.0.0.1','localhost'}:
        raise SystemExit('This restore rehearsal is restricted to the isolated LOCAL services')
    manifest=json.loads((a.backup/'manifest.json').read_text())
    for name,expected in manifest['files'].items():
        path=(a.backup/name).resolve()
        if path.parent!=a.backup.resolve():raise ValueError('Invalid backup path')
        h=sha256()
        with path.open('rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
        if h.hexdigest()!=expected:raise ValueError('Backup checksum mismatch')
    suffix=uuid4().hex[:12];database='vietlegal_restore_check_'+suffix;collection='vietlegal_restore_check_'+suffix
    created_db=False;created_collection=False;q=client({});result={}
    try:
        with psycopg.connect(dsn,dbname='postgres',autocommit=True) as admin:
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(database)));created_db=True
        env={**os.environ,'PGHOST':dburl.hostname,'PGPORT':str(dburl.port or 5432),
             'PGUSER':unquote(dburl.username),'PGPASSWORD':unquote(dburl.password),'PGDATABASE':database}
        executable=root/'data/services/postgres/pgsql/bin/pg_restore.exe'
        subprocess.run([str(executable),'--exit-on-error','--no-owner','--no-acl','--dbname',database,str(a.backup/'postgres.dump')],env=env,check=True)
        with psycopg.connect(dsn,dbname=database) as restored:
            records=restored.execute('SELECT count(*) FROM vl_records').fetchone()[0]
            releases=restored.execute("SELECT count(*) FROM vl_releases WHERE state='active'").fetchone()[0]
            users=restored.execute('SELECT count(*) FROM vl_users').fetchone()[0]
        if records!=70428 or releases!=1 or users<1:raise AssertionError('PostgreSQL restore count mismatch')
        result['postgresql']={'records':records,'active_releases':releases,'users_present':True}
        name='vietlegal_bge_20261029'
        # Upload from an opened file streams bytes; it does not load a 1+ GB snapshot into RAM.
        created_collection=True  # Cleanup even after a partial restore failure.
        with (a.backup/(name+'.snapshot')).open('rb') as f:
            r=httpx.post(qurl+'/collections/'+collection+'/snapshots/upload',params={'wait':'true','priority':'snapshot'},
                         files={'snapshot':(name+'.snapshot',f,'application/octet-stream')},timeout=600,trust_env=False)
            r.raise_for_status()
        count=q.count(collection,exact=True).count
        sample=[0,1234,60000,120000,184913]
        original={r.id:r for r in q.retrieve(name,sample,with_vectors=True)}
        for row in q.retrieve(collection,sample,with_vectors=True):
            if row.payload!=original[row.id].payload or not np.allclose(row.vector,original[row.id].vector,atol=1e-7):
                raise AssertionError('Qdrant restored mapping/vector mismatch')
        if count!=184914:raise AssertionError('Qdrant restored count mismatch')
        result['qdrant']={'points':count,'verified_vector_payload_samples':len(sample)};result['passed']=True
    finally:
        if created_collection and q.collection_exists(collection):q.delete_collection(collection)
        q.close()
        if created_db:
            assert database.startswith('vietlegal_restore_check_')
            with psycopg.connect(dsn,dbname='postgres',autocommit=True) as admin:
                admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(database)))
    output=root/'reports/upgrade/restore.json';output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))
