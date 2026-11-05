"""Explicit remote-only import of the existing BGE snapshot; no local service reconfiguration."""
import argparse
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.configure_cloud_free import validate
from scripts.migrate_database import migrate

ROOT=Path(__file__).resolve().parents[1]

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--private-config',type=Path,default=ROOT/'data/runtime/cloud-private/cloud-config.json')
    a=p.parse_args()
    values=json.loads(a.private_config.read_text(encoding='utf-8'))
    validate(values)
    required=('VIETLEGAL_DATABASE_URL','VIETLEGAL_QDRANT_URL','VIETLEGAL_QDRANT_API_KEY','VIETLEGAL_SERVICE_HOSTS')
    if any(not values.get(k) for k in required):raise SystemExit('Remote database/vector settings are incomplete')
    for key,value in values.items():
        if key.startswith('VIETLEGAL_'):os.environ[key]=str(value)
    os.environ['VIETLEGAL_PRIVATE_CONFIG_FILE']=str(a.private_config.resolve())
    print('Importing only the pinned public snapshot and existing vectors. No accounts/history/private files are copied.',flush=True)
    migrate(ROOT/'config.bge.yaml','bge-20261029','vietlegal_bge_20261029')
    print('Cloud source release activated. Full-text cache is built on the HF worker; no PG text-search duplicate is imported.')
