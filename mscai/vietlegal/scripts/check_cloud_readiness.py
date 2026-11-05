"""Read-only preflight. Does not provision, publish, migrate or trigger GPU generation."""
import argparse
import json
import os
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ENV_REQUIRED = ('VIETLEGAL_DATABASE_URL', 'VIETLEGAL_QDRANT_URL', 'VIETLEGAL_QDRANT_API_KEY',
                'VIETLEGAL_HF_SPACE', 'VIETLEGAL_HF_TOKEN', 'VIETLEGAL_SPACE_SECRET',
                'VIETLEGAL_PUBLIC_ORIGINS', 'VIETLEGAL_S3_ENDPOINT', 'VIETLEGAL_S3_BUCKET',
                'VIETLEGAL_S3_ACCESS_KEY', 'VIETLEGAL_S3_SECRET_KEY')


def check(live=False):
    missing = [name for name in ENV_REQUIRED if not os.environ.get(name)]
    result = {'configured': not missing, 'missing_variable_names': missing,
              'live_checks_requested': live, 'gpu_generation_triggered': False}
    live_missing=[name for name in missing if name!='VIETLEGAL_PUBLIC_ORIGINS']
    if live and not live_missing:
        from vietlegal.database import connect
        from vietlegal.qdrant_bge import client
        from vietlegal.space_rpc import call
        with connect() as db:
            result['database_bytes'] = db.execute('SELECT pg_database_size(current_database()) AS n').fetchone()['n']
            row = db.execute("SELECT manifest FROM vl_releases WHERE id='bge-20261029' AND state='active'").fetchone()
            result['release_active'] = bool(row)
            result['records'] = db.execute("SELECT count(*) AS n FROM vl_records WHERE release_id='bge-20261029'").fetchone()['n']
        q = client({})
        try:
            result['vectors'] = q.count('vietlegal_bge_20261029', exact=True).count
        finally:
            q.close()
        # CPU-only RPC; verifies model worker is awake and source API can load the verified release.
        status = call('source_http', {'method': 'GET', 'path': '/api/v1/legal/status', 'query': '', 'body': ''}, timeout=300)
        result['worker_status'] = status
        result['serving_counts_match'] = (result['records'] == 70428 and result['vectors'] == 184914
            and status.get('status') == 200 and status['body'].get('searchable_record_count') == 70417)
        semantic=status.get('body',{}).get('semantic_index',{})
        result['compatible_model_metadata']=(semantic.get('model_id')=='BAAI/bge-m3' and
            semantic.get('dimension')==1024 and status.get('body',{}).get('generation_model')=='Qwen/Qwen2.5-7B-Instruct')
        from vietlegal.object_store import ObjectStore
        store=ObjectStore();store.s3.head_bucket(Bucket=store.bucket)
        result['private_bucket_accessible']=True
        result['model_inference_tested_by_this_check']=False
    return result


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser()
    p.add_argument('--live', action='store_true')
    p.add_argument('--private-config', type=Path)
    p.add_argument('--report', type=Path)
    a = p.parse_args()
    if a.private_config:
        # Explicit opt-in only; never overwrite the running local service's private-config.json.
        values = json.loads(a.private_config.read_text(encoding='utf-8'))
        os.environ.update({k: str(v) for k, v in values.items() if k.startswith('VIETLEGAL_')})
    try:
        result = check(a.live)
    except Exception as error:
        result = {'configured': False, 'live_check_error_type': type(error).__name__,
                  'note': 'Check provider console privately; credentials/error bodies are intentionally omitted.'}
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
