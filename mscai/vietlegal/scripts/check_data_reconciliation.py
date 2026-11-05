"""Read-only reconciliation of the authoritative upload manifest and Qdrant."""
import json
from collections import Counter
from pathlib import Path
import sys
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.database import connect
from vietlegal.qdrant_bge import client
from vietlegal.ingestion import COLLECTION
from vietlegal.ingestion_identity import content_hash,recipe

if __name__=='__main__':
    load_environment();root=Path(__file__).resolve().parents[1]
    config=yaml.safe_load((root/'config.upgrade.yaml').read_text());fingerprint,_=recipe(config)
    with connect() as db:
        release=db.execute("SELECT manifest FROM vl_releases WHERE id=%s AND state='active'",(config['data']['release_id'],)).fetchone()['manifest']
        rows={str(r['id']):r for r in db.execute('SELECT id,state,metadata FROM vl_uploads')}
    counts=Counter();orphans=0;inactive=0;wrong=0;q=client(config['retrieval']['cpu_dense'])
    try:
        base_count=q.count(config['retrieval']['cpu_dense']['collection'],exact=True).count
        if q.collection_exists(COLLECTION):
            offset=None
            while True:
                points,offset=q.scroll(COLLECTION,offset=offset,limit=256,with_payload=True,with_vectors=False)
                for point in points:
                    payload=point.payload;uid=payload.get('upload_id');row=rows.get(uid)
                    if not row:orphans+=1;continue
                    if row['state'] not in {'ready','review'}:inactive+=1;continue
                    counts[uid]+=1;meta=row['metadata']
                    if meta.get('index_fingerprint'):
                        a,b=payload.get('start',-1),payload.get('end',-1);text=meta.get('text','')
                        if (payload.get('index_fingerprint')!=fingerprint or not 0<=a<b<=len(text)
                            or payload.get('chunk_hash')!=content_hash(text[a:b])):wrong+=1
                if offset is None:break
    finally:q.close()
    mismatched=[uid for uid,row in rows.items() if row['state'] in {'ready','review'} and counts[uid]!=row['metadata'].get('chunks',0)]
    result={'serving_consistent':base_count==release['passages'] and not mismatched and wrong==0,
            'base_points':base_count,'expected_base_points':release['passages'],
            'ready_or_review_uploads':sum(r['state'] in {'ready','review'} for r in rows.values()),
            'upload_count_mismatches':len(mismatched),'invalid_active_chunk_mappings':wrong,
            'vectors_without_manifest':orphans,'inactive_vectors_pending_cleanup':inactive,
            'policy':'Report only; never delete unrecognized vectors or infer legal repeal from absent files.'}
    output=root/'reports/upgrade/reconciliation.json';output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))
    if not result['serving_consistent']:raise SystemExit(1)
