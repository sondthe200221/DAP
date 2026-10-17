"""Build a local Qdrant index from preserved corpus vectors, without encoding."""
import argparse
import json
from pathlib import Path
import uuid
import sqlite3
import pyarrow.parquet as pq
from qdrant_client import QdrantClient, models

def build(data, output):
    manifest = json.loads((data/'corpus_manifest.json').read_text())
    output.mkdir(parents=True, exist_ok=True)
    client = QdrantClient(path=str(output))
    if client.collection_exists('vietlegal'):
        raise ValueError('Index exists: choose a new output directory to avoid stale points')
    client.create_collection('vietlegal', vectors_config=models.VectorParams(size=4096, distance=models.Distance.COSINE))
    # qdrant-client 1.19.1 local mode commits each point to SQLite. WAL avoids
    # a journal create/delete for each of 6k points on Windows. No vector edits.
    database = output / 'collection' / 'vietlegal' / 'storage.sqlite'
    with sqlite3.connect(database) as connection:
        connection.execute('PRAGMA journal_mode=WAL')
    count = 0
    for path in sorted(data.glob('*_filtered.parquet')):
        for batch in pq.ParquetFile(path).iter_batches(batch_size=64):
            rows = batch.to_pylist()
            points = [models.PointStruct(id=str(uuid.UUID(r['id'])), vector=r['embedding'],
                      payload={'record_id':r['id'], 'source':r['source'], 'doc_type':r['doc_type'],
                               'law_id':r['law_id'], **{k:v for k,v in json.loads(r['metadata']).items() if k in {'topic_number','category','is_precedent'}}}) for r in rows]
            client.upsert('vietlegal', points=points, wait=True)
            count += len(points)
            print(f'Indexed {count}/{manifest["count"]}', flush=True)
    actual = client.count('vietlegal', exact=True).count
    client.close()
    if actual != manifest['count'] or count != actual:
        raise ValueError('Index count mismatch')
    (output/'index_manifest.json').write_text(json.dumps({**manifest, 'indexed_count':actual}, indent=2))
    print(f'Indexed {actual} vectors. Query compatibility is a separate gate.')

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--data',type=Path,default=Path('data/processed')); p.add_argument('--output',type=Path,default=Path('data/qdrant'))
    args=p.parse_args(); build(args.data,args.output)
