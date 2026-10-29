"""Finish this local BGE deployment only after the index and HTTP smoke checks pass."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.run_local import stop_owned,wait_http
from vietlegal.cpu_dense import hash_file
from vietlegal.api import ROOT


def main(old_launcher_pid):
    runtime=ROOT/'data/runtime';runtime.mkdir(parents=True,exist_ok=True)
    report_path=runtime/'bge-activation.json'
    expected_config=hash_file(ROOT/'config.yaml')
    index=ROOT/'data/bge-m3-full-20261029/index_manifest.json'
    report={'status':'waiting_for_index','old_launcher_pid':old_launcher_pid}
    report_path.write_text(json.dumps(report,indent=2))
    candidate=None; serving=None; switched=False; backup=None
    flags={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
    try:
        deadline=time.monotonic()+24*3600
        while not index.exists():
            if time.monotonic()>deadline:raise TimeoutError('BGE index build exceeded deployment wait window')
            error_log=ROOT/'data/bge-build-error.log'
            if error_log.exists() and 'Traceback' in error_log.read_text(encoding='utf-8',errors='replace'):
                raise RuntimeError('BGE build failed; see data/bge-build-error.log; checkpoint preserved')
            time.sleep(10)
        env={**os.environ,'VIETLEGAL_CONFIG':str(ROOT/'config.bge.yaml'),'PYTHONIOENCODING':'utf-8'}
        with (runtime/'bge-candidate.log').open('w',encoding='utf-8') as log:
            candidate=subprocess.Popen([sys.executable,'-m','uvicorn','vietlegal.api:app','--host','127.0.0.1','--port','8024'],
                cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,**flags)
            wait_http('http://127.0.0.1:8024/health',candidate,timeout=180)
            with httpx.Client(trust_env=False,timeout=180) as c:
                status=c.get('http://127.0.0.1:8024/api/v1/legal/status');status.raise_for_status();status=status.json()
            if (status['record_count']!=70428 or status['searchable_record_count']!=70417
                    or status['semantic_index']['model_id']!='BAAI/bge-m3'
                    or status['semantic_index']['dimension']!=1024 or status['supplement_record_count']!=1746):
                raise ValueError('BGE candidate count/model validation failed')
            subprocess.run([sys.executable,'scripts/smoke_ollama.py','--base-url','http://127.0.0.1:8024',
                '--output','reports/bge_ollama_smoke.json'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,**flags)
        stop_owned(candidate);candidate=None
        if hash_file(ROOT/'config.yaml')!=expected_config:
            raise RuntimeError('Default config changed during build; candidate kept, no automatic overwrite')
        # Confirm identity before stopping the old launcher created in this chat.
        if os.name!='nt':raise RuntimeError('Automatic launcher handoff is Windows-only')
        command=f"(Get-CimInstance Win32_Process -Filter 'ProcessId={old_launcher_pid}').CommandLine"
        process=subprocess.run(['powershell.exe','-NoProfile','-Command',command],capture_output=True,text=True,check=True,**flags)
        if 'scripts/run_local.py' not in process.stdout and 'scripts\\run_local.py' not in process.stdout:
            raise RuntimeError('Old launcher identity changed; candidate remains available without stopping any process')
        backup=runtime/'config-before-bge-20261029.yaml'
        if backup.exists():raise FileExistsError('Config backup already exists; preserve it')
        backup.write_bytes((ROOT/'config.yaml').read_bytes())
        subprocess.run(['taskkill','/PID',str(old_launcher_pid),'/T','/F'],check=True,capture_output=True,**flags)
        switched=True
        temporary=ROOT/'config.bge-activation.tmp'
        temporary.write_bytes((ROOT/'config.bge.yaml').read_bytes());os.replace(temporary,ROOT/'config.yaml')
        with (runtime/'bge-serving.log').open('w',encoding='utf-8') as log:
            serving=subprocess.Popen([sys.executable,'scripts/run_local.py','--no-browser'],cwd=ROOT,
                env={**env,'VIETLEGAL_CONFIG':str(ROOT/'config.yaml')},stdout=log,stderr=subprocess.STDOUT,**flags)
            wait_http('http://127.0.0.1:5173/backend-api/health',serving,timeout=180)
        report.update(status='active',launcher_pid=serving.pid,record_count=70428,
            searchable_record_count=70417,model='BAAI/bge-m3',dimension=1024,
            legal_correctness_verified=False)
    except Exception as error:
        report.update(status='failed',error=str(error))
        if switched and backup is not None:
            if serving is not None:stop_owned(serving)
            (ROOT/'config.yaml').write_bytes(backup.read_bytes())
            with (runtime/'bge-rollback.log').open('w',encoding='utf-8') as log:
                restored=subprocess.Popen([sys.executable,'scripts/run_local.py','--no-browser'],cwd=ROOT,
                    env={**os.environ,'VIETLEGAL_CONFIG':str(ROOT/'config.yaml')},stdout=log,stderr=subprocess.STDOUT,**flags)
            report.update(rollback_launcher_pid=restored.pid,default_config_restored=True)
        raise
    finally:
        if candidate is not None:stop_owned(candidate)
        report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--old-launcher-pid',required=True,type=int)
    main(p.parse_args().old_launcher_pid)
