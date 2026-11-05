"""Build a separate compact search table; preserve the old table without changes."""
import json
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.database import connect,schema_lock,secure_tables

def signature(db,table):
    assert table in {'vl_text_entries','vl_text_entries_v2','vl_text_entries_v3'}
    return db.execute("SELECT count(*) AS rows,md5(string_agg(md5(row(release_id,id,document_id,source,doc_type,published,article,areas,search)::text),'' ORDER BY release_id,id)) AS signature FROM "+table).fetchone()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--compressed-candidate',action='store_true');args=parser.parse_args()
    load_environment();target='vl_text_entries_v3' if args.compressed_candidate else 'vl_text_entries_v2'
    source='vl_text_entries_v2' if args.compressed_candidate else 'vl_text_entries'
    with connect() as db:
        schema_lock(db);before=signature(db,source)
        db.execute('CREATE TABLE IF NOT EXISTS '+target+''' (
          release_id text,id text,document_id text,source text,doc_type text,published date,
          article text,areas text[],search tsvector NOT NULL,PRIMARY KEY(release_id,id))'''+
          (' WITH (toast_tuple_target=512)' if args.compressed_candidate else ''))
        if args.compressed_candidate:db.execute('ALTER TABLE '+target+' ALTER COLUMN search SET STORAGE MAIN')
        expression='search::text::tsvector' if args.compressed_candidate else 'search'
        db.execute('INSERT INTO '+target+' SELECT release_id,id,document_id,source,doc_type,published,article,areas,'+expression+
          ' FROM '+source+' ON CONFLICT(release_id,id) DO NOTHING')
        index='vl_text_gin_v3' if args.compressed_candidate else 'vl_text_gin_v2'
        db.execute('CREATE INDEX IF NOT EXISTS '+index+' ON '+target+' USING gin(search)')
        secure_tables(db)
        after=signature(db,target)
        if after!=before:raise AssertionError('Derived search signature differs; candidate transaction aborted')
        sizes={r['relname']:r['bytes'] for r in db.execute("SELECT relname,pg_total_relation_size(relid) AS bytes FROM pg_statio_user_tables WHERE relname IN ('vl_text_entries','vl_text_entries_v2','vl_text_entries_v3')")}
        database_bytes=db.execute('SELECT pg_database_size(current_database()) AS n').fetchone()['n']
    result={'passed':True,'search_signature':before,'table_bytes':sizes,'old_table_preserved':True,
            'local_database_bytes_with_both_tables':database_bytes,
            'target_table':target,'estimated_fresh_database_bytes':database_bytes-sum(n for name,n in sizes.items() if name!=target)}
    Path('reports/upgrade/compact-search'+('-v3' if args.compressed_candidate else '')+'.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))
