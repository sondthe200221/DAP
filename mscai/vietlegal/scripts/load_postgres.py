"""Transactional upsert into a dedicated VietLegal database, preserving float64."""
import argparse
import json
import os
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb
import pyarrow.parquet as pq

SCHEMA = '''CREATE TABLE IF NOT EXISTS legal_knowledge_records (
 id TEXT PRIMARY KEY, law_id TEXT NOT NULL, law_name TEXT NOT NULL,
 doc_type TEXT NOT NULL, article TEXT NOT NULL, article_title TEXT NOT NULL,
 content TEXT NOT NULL CHECK (length(trim(content)) > 0), author TEXT NOT NULL,
 source TEXT NOT NULL, source_url TEXT NOT NULL, metadata JSONB NOT NULL,
 embedding DOUBLE PRECISION[] NOT NULL CHECK (cardinality(embedding)=4096),
 embedding_model_id TEXT NOT NULL
)'''
FIELDS = ['id','law_id','law_name','doc_type','article','article_title','content','author','source','source_url','metadata','embedding','embedding_model_id']

def load(data, dsn):
    manifest=json.loads((data/'corpus_manifest.json').read_text())
    count=0
    with psycopg.connect(dsn, connect_timeout=10) as conn:
        conn.execute(SCHEMA)
        sql='INSERT INTO legal_knowledge_records ('+','.join(FIELDS)+') VALUES ('+','.join(['%s']*len(FIELDS))+') ON CONFLICT(id) DO UPDATE SET '+','.join(f'{f}=EXCLUDED.{f}' for f in FIELDS[1:])
        with conn.cursor() as cur:
            for path in sorted(data.glob('*_filtered.parquet')):
                for batch in pq.ParquetFile(path).iter_batches(batch_size=64):
                    rows=batch.to_pylist()
                    for row in rows:
                        row['metadata']=Jsonb(json.loads(row['metadata']))
                    cur.executemany(sql, [tuple(r[f] for f in FIELDS) for r in rows])
                    count+=len(rows)
        if count != manifest['count']:
            raise ValueError('Input count does not match manifest; transaction rolled back')
        total=conn.execute('SELECT count(*) FROM legal_knowledge_records').fetchone()[0]
    print(json.dumps({'upserted':count,'database_total':total}))

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--data',type=Path,default=Path('data/processed')); args=p.parse_args()
    load(args.data, os.environ['VIETLEGAL_DATABASE_URL'])
