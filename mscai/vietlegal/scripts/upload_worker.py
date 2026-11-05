"""Run separately from web requests; jobs and leases are durable in PostgreSQL."""
import argparse
import os
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.ingestion import process_one,cleanup_one
from vietlegal.database import initialize

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',default='config.upgrade.yaml');p.add_argument('--once',action='store_true');a=p.parse_args()
    load_environment();os.environ['VIETLEGAL_CONFIG']=str(Path(a.config).resolve())
    import yaml
    # Parsing uploads needs the indexing recipe, not 70k existing legal records.
    config=yaml.safe_load(Path(a.config).read_text(encoding='utf-8'));initialize()
    while True:
        try:
            cleaned=cleanup_one(config)
            worked=process_one(config) or cleaned
        except Exception as error:
            # Service outages are retried; do not terminate the web application.
            print('Upload worker retry:',type(error).__name__,flush=True)
            worked=False
            if not a.once:time.sleep(5)
        if a.once:break
        if not worked:time.sleep(2)
