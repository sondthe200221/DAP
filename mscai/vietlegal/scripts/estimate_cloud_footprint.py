"""Read-only size estimate for a fresh deployment; does not drop old local tables."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.database import connect

if __name__=='__main__':
    load_environment()
    with connect() as db:
        tables={r['relname']:r['bytes'] for r in db.execute(
            'SELECT relname,pg_total_relation_size(relid) AS bytes FROM pg_statio_user_tables')}
        core={k:tables[k] for k in ('vl_records','vl_releases','vl_assets')}
        total=db.execute('SELECT pg_database_size(current_database()) AS n').fetchone()['n']
    baseline=max(0,total-sum(tables.values()))
    report={'core_tables_bytes':core,'core_bytes':sum(core.values()),'local_database_baseline_estimate':baseline,
            'fresh_database_estimate_before_cloud_platform_and_growth':sum(core.values())+baseline,
            'pg_text_search_duplicate_imported':False,'existing_tables_modified':False,
            'supabase_actual_size_verified':False,'note':'Cloud platform tables/growth must be measured after import.'}
    path=Path(__file__).resolve().parents[1]/'reports/upgrade/cloud-footprint.json'
    path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
