"""Supervise only the isolated upgrade API, UI and upload worker."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.run_local import free_port,wait_http,stop_owned
from vietlegal.settings import load_environment

ROOT=Path(__file__).resolve().parents[1]
UI=ROOT.parent/'src/ui'

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',default=str(ROOT/'config.upgrade.yaml'));p.add_argument('--api-port',type=int,default=8123);p.add_argument('--ui-port',type=int,default=5273);a=p.parse_args()
    load_environment();config=Path(a.config).resolve();runtime=ROOT/'data/runtime';runtime.mkdir(parents=True,exist_ok=True)
    for port in (a.api_port,a.ui_port):free_port(port)
    env={**os.environ,'VIETLEGAL_CONFIG':str(config),'BACKEND_BASE_URL':f'http://127.0.0.1:{a.api_port}',
         'PORT':str(a.ui_port),'HOSTNAME':'127.0.0.1','NEXT_TELEMETRY_DISABLED':'1'}
    flags={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
    node=shutil.which('node')
    if not node:raise SystemExit('Node.js is required')
    fingerprint=hashlib.sha256()
    for path in sorted(p for folder in ('app','lib') for p in (UI/folder).rglob('*') if p.is_file()):fingerprint.update(path.read_bytes())
    marker=runtime/'upgrade-ui.sha256'
    if not (UI/'.next/BUILD_ID').exists() or not marker.exists() or marker.read_text()!=fingerprint.hexdigest():
        print('Building upgrade UI; log: data/runtime/upgrade-build.log',flush=True)
        with (runtime/'upgrade-build.log').open('w',encoding='utf-8') as log:
            subprocess.run([node,str(UI/'node_modules/next/dist/bin/next'),'build'],cwd=UI,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,**flags)
        marker.write_text(fingerprint.hexdigest())
    standalone=UI/'.next/standalone'
    shutil.copytree(UI/'.next/static',standalone/'.next/static',dirs_exist_ok=True)
    if (UI/'public').exists():shutil.copytree(UI/'public',standalone/'public',dirs_exist_ok=True)
    commands=[('api',[sys.executable,'-m','uvicorn','vietlegal.api:app','--host','127.0.0.1','--port',str(a.api_port),'--no-proxy-headers'],ROOT),
              ('worker',[sys.executable,'scripts/upload_worker.py','--config',str(config)],ROOT),
              ('ui',[node,str(standalone/'server.js')],UI)]
    children=[];handles=[]
    try:
        for name,command,cwd in commands:
            log=(runtime/f'upgrade-{name}-supervised.log').open('w',encoding='utf-8');handles.append(log)
            children.append(subprocess.Popen(command,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,**flags))
        wait_http(f'http://127.0.0.1:{a.api_port}/health',children[0],timeout=180)
        wait_http(f'http://127.0.0.1:{a.ui_port}/vietlegal',children[2],timeout=180)
        print(f'Upgrade ready: http://127.0.0.1:{a.ui_port}/vietlegal',flush=True)
        while all(p.poll() is None for p in children):time.sleep(.5)
        raise RuntimeError('An upgrade service exited; see upgrade-*-supervised.log')
    except KeyboardInterrupt:print('Stopping owned upgrade processes')
    finally:
        for child in reversed(children):stop_owned(child)
        for handle in handles:handle.close()
