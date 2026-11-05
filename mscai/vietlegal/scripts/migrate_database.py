"""Import the pinned BGE snapshot into PostgreSQL/Qdrant without re-embedding."""
import argparse
import json
import os
from pathlib import Path
import sys
import numpy as np
from psycopg.types.json import Jsonb
from qdrant_client import models
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.database import connect,initialize
from vietlegal.cpu_dense import hash_file,snapshot_hash
from vietlegal.bge import BgeDenseRetriever
from vietlegal.qdrant_bge import client

ROOT=Path(__file__).resolve().parents[1]

def migrate(source_config,release_id,collection):
    from vietlegal.settings import load_environment
    load_environment()
    os.environ['VIETLEGAL_CONFIG']=str(source_config.resolve())
    from vietlegal.api import load_snapshot
    records,config,corpus=load_snapshot()
    dense=BgeDenseRetriever(records,config['retrieval']['cpu_dense'])
    manifest=dense.manifest
    if manifest['snapshot_sha256']!=snapshot_hash(records):raise ValueError('Snapshot mismatch')
    initialize();q=client({})
    try:
        with connect() as db:
            old=db.execute('SELECT state,manifest FROM vl_releases WHERE id=%s',(release_id,)).fetchone()
            if old and old['manifest']!=manifest:raise ValueError('Release id belongs to different content')
            if old and old['state']=='active':
                if q.count(collection,exact=True).count!=manifest['passages']:raise ValueError('Active release count mismatch')
                print('Already active; no data overwritten');return
            # Catalog bytes remain byte-for-byte preserved in PostgreSQL for existing source checks.
            assets={}
            portable=json.loads(json.dumps(config))
            for key,value in config['data'].items():
                if key in {'records','manifest'} or not isinstance(value,str):continue
                path=Path(value)
                if not path.is_absolute():path=source_config.parent/path
                if path.is_file():
                    for item in [path,path.with_suffix('.manifest.json')]:
                        if item.is_file():assets[item.name]=(item.read_bytes(),hash_file(item))
                    portable['data'][key]='pgasset://'+release_id+'/'+path.name
            db.execute('INSERT INTO vl_releases(id,config,manifest) VALUES (%s,%s,%s) ON CONFLICT(id) DO UPDATE SET config=excluded.config',
                       (release_id,Jsonb(portable),Jsonb(manifest)))
            with db.cursor() as cur:
                cur.executemany('INSERT INTO vl_records(release_id,id,ordinal,body) VALUES (%s,%s,%s,%s) ON CONFLICT(release_id,id) DO NOTHING',
                                [(release_id,r['id'],i,Jsonb(r)) for i,r in enumerate(records)])
                cur.executemany('INSERT INTO vl_assets(release_id,name,content,sha256) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING',
                                [(release_id,k,v,h) for k,(v,h) in assets.items()])
        if not q.collection_exists(collection):
            q.create_collection(collection,vectors_config=models.VectorParams(size=1024,distance=models.Distance.COSINE,on_disk=True),
                                hnsw_config=models.HnswConfigDiff(m=0))
            q.create_payload_index(collection,'record_id',models.PayloadSchemaType.KEYWORD,wait=True)
        for start in range(0,len(dense.passages),256):
            batch=dense.passages[start:start+256]
            points=[models.PointStruct(id=start+j,vector=dense.vectors[start+j].tolist(),payload={
                **p,'passage_index':start+j,'release_id':release_id,
                'content_sha256':__import__('hashlib').sha256(records[p['record_index']]['content'].encode()).hexdigest()})
                for j,p in enumerate(batch)]
            q.upsert(collection,points,wait=True)
            if start%4096==0:print(f'Imported {start+len(batch)}/{len(dense.passages)}',flush=True)
        if q.count(collection,exact=True).count!=manifest['passages']:raise ValueError('Qdrant count mismatch')
        with connect() as db:
            count=db.execute('SELECT count(*) AS n FROM vl_records WHERE release_id=%s',(release_id,)).fetchone()['n']
            if count!=len(records):raise ValueError('PostgreSQL count mismatch')
        # Verify every payload mapping and a distributed sample of vectors.
        offset=None;seen=set()
        while True:
            points,offset=q.scroll(collection,limit=1024,offset=offset,with_payload=True,with_vectors=False)
            for point in points:
                i=int(point.id);p=dense.passages[i]
                if any(point.payload[k]!=p[k] for k in ('record_id','record_index','start','end')):raise ValueError('Mapping drift')
                seen.add(i)
            if offset is None:break
        if len(seen)!=manifest['passages']:raise ValueError('Missing passage ids')
        sample=np.linspace(0,len(dense.passages)-1,64,dtype=int).tolist()
        for point in q.retrieve(collection,sample,with_vectors=True):
            if not np.allclose(point.vector,dense.vectors[int(point.id)],atol=2e-6):raise ValueError('Vector drift')
        with connect() as db:db.execute("UPDATE vl_releases SET state='active' WHERE id=%s",(release_id,))
        print('ACTIVATED',release_id,len(records),len(seen),flush=True)
    finally:q.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',type=Path,default=ROOT/'config.bge.yaml');p.add_argument('--release',default='bge-20261029');p.add_argument('--collection',default='vietlegal_bge_20261029')
    a=p.parse_args();migrate(a.config,a.release,a.collection)
