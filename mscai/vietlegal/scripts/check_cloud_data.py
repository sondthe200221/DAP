"""Compare complete PostgreSQL source bodies/catalog bytes between local and cloud releases."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import psycopg

ROOT=Path(__file__).resolve().parents[1]
RELEASE='bge-20261029'


def signature(dsn):
    with psycopg.connect(dsn,connect_timeout=15) as db:
        db.execute('SET TRANSACTION READ ONLY')
        count,body_hash=db.execute("""SELECT count(*),md5(string_agg(id||':'||md5(body::text),'' ORDER BY ordinal))
            FROM vl_records WHERE release_id=%s""",(RELEASE,)).fetchone()
        assets=db.execute("""SELECT name,sha256,md5(content) FROM vl_assets
            WHERE release_id=%s ORDER BY name""",(RELEASE,)).fetchall()
        row=db.execute('SELECT state,manifest FROM vl_releases WHERE id=%s',(RELEASE,)).fetchone()
        size=db.execute('SELECT pg_database_size(current_database())').fetchone()[0]
        return {'records':count,'canonical_body_md5':body_hash,'assets':assets,
                'state':row[0],'manifest':row[1],'database_bytes':size}


if __name__=='__main__':
    local=json.loads((ROOT/'data/runtime/private-config.json').read_text(encoding='utf-8-sig'))
    cloud=json.loads((ROOT/'data/runtime/cloud-private/cloud-config.json').read_text(encoding='utf-8'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        a,b=pool.map(signature,[local['VIETLEGAL_DATABASE_URL'],cloud['VIETLEGAL_DATABASE_URL']])
    checks={'record_count':a['records']==b['records']==70428,
            'all_record_bodies':a['canonical_body_md5']==b['canonical_body_md5'],
            'all_catalog_bytes':a['assets']==b['assets'],'manifest':a['manifest']==b['manifest'],
            'cloud_release_active':b['state']=='active'}
    report={'passed':all(checks.values()),'checks':checks,'cloud_database_bytes':b['database_bytes'],
            'records':b['records'],'catalogs':len(b['assets']),
            'canonical_body_md5':b['canonical_body_md5'],'credential_values_printed':False}
    (ROOT/'reports/upgrade/cloud-data-parity.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    if not report['passed']:raise SystemExit(1)
