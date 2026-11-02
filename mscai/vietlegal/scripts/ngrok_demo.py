"""Password-protected demo of the local UI. Credentials stay under ignored data/."""
import argparse
from datetime import datetime,timezone
import getpass
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import time
import httpx
import yaml

ROOT=Path(__file__).resolve().parents[1]
RUNTIME=ROOT/'data/runtime/ngrok-demo'
AGENT=RUNTIME/'agent.yml'
POLICY=RUNTIME/'policy.yml'
STATE=RUNTIME/'status.json'


def configured_agent():
    candidates=[AGENT,Path(os.environ.get('LOCALAPPDATA',''))/'ngrok/ngrok.yml',Path.home()/'.ngrok2/ngrok.yml']
    for path in candidates:
        if not path.is_file():continue
        value=yaml.safe_load(path.read_text(encoding='utf-8')) or {}
        if value.get('authtoken') or value.get('agent',{}).get('authtoken'):return path
    return None


def configure():
    token=getpass.getpass('Dan Authtoken ngrok vao day (ma duoc an khi nhap): ').strip()
    if not token or any(c.isspace() for c in token):raise ValueError('Ma ket noi khong hop le; can Authtoken, khong phai email/mat khau.')
    RUNTIME.mkdir(parents=True,exist_ok=True)
    value={'version':'3','agent':{'authtoken':token,'web_addr':'127.0.0.1:4040'}}
    AGENT.write_text(yaml.safe_dump(value,sort_keys=False),encoding='utf-8')
    print('Da luu ma ket noi tren may. Ma khong duoc in ra hoac dua vao Git.')


def readiness():
    binary=shutil.which('ngrok')
    if not binary:raise RuntimeError('Chua co ngrok. Cai ban Microsoft Store: winget install --id 9MVS1J51GMK6 --source msstore')
    with httpx.Client(trust_env=False,timeout=30) as c:
        r=c.get('http://127.0.0.1:5173/vietlegal');r.raise_for_status()
        if 'VietLegal' not in r.text:raise RuntimeError('Cong 5173 khong phai ung dung VietLegal.')
        r=c.get('http://127.0.0.1:5173/backend-api/api/v1/legal/status');r.raise_for_status()
        status=r.json()
        if status.get('status')!='ok':raise RuntimeError('Ung dung chua san sang.')
    return binary,configured_agent()


def prepare_policy():
    RUNTIME.mkdir(parents=True,exist_ok=True)
    credentials_path=RUNTIME/'viewer-credentials.json'
    if credentials_path.exists():credentials=json.loads(credentials_path.read_text(encoding='utf-8'))
    else:
        credentials={'username':'demo','password':secrets.token_urlsafe(18)}
        credentials_path.write_text(json.dumps(credentials,indent=2),encoding='utf-8')
    policy={'on_http_request':[
        {'actions':[{'type':'basic-auth','config':{'credentials':[credentials['username']+':'+credentials['password']]}}]},
        {'expressions':["!(req.url.path.startsWith('/vietlegal') || req.url.path.startsWith('/_next/') || req.url.path.startsWith('/backend-api/api/v1/legal/') || req.url.path == '/favicon.ico')"],
         'actions':[{'type':'deny'}]}]}
    POLICY.write_text(yaml.safe_dump(policy,sort_keys=False),encoding='utf-8')
    return credentials_path


def recorded_agent_running(state):
    """A saved 'active' flag is not proof that an agent survived a reboot."""
    pid=int(state.get('pid',0))
    if pid<=0:return False
    if os.name=='nt':
        query=f'$p=Get-CimInstance Win32_Process -Filter "ProcessId={pid}"; if ($p) {{ $p | Select-Object Name,CommandLine | ConvertTo-Json -Compress }}'
        result=subprocess.run(['powershell.exe','-NoProfile','-Command',query],capture_output=True,text=True,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:raise RuntimeError('Chua kiem tra duoc tien trinh demo cu; khong mo them agent.')
        if not result.stdout.strip():return False
        process=json.loads(result.stdout)
        return process.get('Name','').casefold()=='ngrok.exe' and str(POLICY).casefold() in (process.get('CommandLine') or '').casefold()
    try:os.kill(pid,0)
    except ProcessLookupError:return False
    except PermissionError:return True
    return True


def start():
    binary,agent=readiness()
    if not agent:raise RuntimeError('Can Authtoken. Chay Configure-VietLegal-Ngrok.ps1 o thu muc repository truoc.')
    if STATE.exists():
        previous=json.loads(STATE.read_text(encoding='utf-8-sig'))
        if previous.get('state') in {'active','starting'} and recorded_agent_running(previous):
            raise RuntimeError('Demo van dang chay. Dung link hien co hoac chay Stop-VietLegal-Demo.ps1 truoc khi mo lai.')
    credentials_path=prepare_policy()
    check=subprocess.run([binary,'config','check','--config',str(agent)],capture_output=True,text=True)
    if check.returncode:raise RuntimeError('Cau hinh ngrok chua hop le. Hay cau hinh lai Authtoken tren may.')
    flags={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
    log=(RUNTIME/'agent.log').open('a',encoding='utf-8')
    process=subprocess.Popen([binary,'http','http://127.0.0.1:5173','--config',str(agent),
                              '--traffic-policy-file',str(POLICY),'--inspect=false','--log','stdout','--log-format','json'],
                             cwd=ROOT,stdout=log,stderr=log,**flags)
    state={'state':'starting','pid':process.pid,'created_at':datetime.now(timezone.utc).isoformat(),
           'upstream':'http://127.0.0.1:5173','credentials_file':str(credentials_path),'auth':'basic-auth'}
    STATE.write_text(json.dumps(state,indent=2),encoding='utf-8')
    try:
        with httpx.Client(trust_env=False,timeout=8) as c:
            for _ in range(40):
                if process.poll() is not None:raise RuntimeError('ngrok chua mo duoc. Xem data/runtime/ngrok-demo/agent.log; chua co link da xac minh.')
                try:
                    r=c.get('http://127.0.0.1:4040/api/tunnels');r.raise_for_status()
                    items=r.json().get('tunnels',[])
                    urls=[t['public_url'] for t in items if t.get('public_url','').startswith('https://') and str(t.get('config',{}).get('addr','')).rstrip('/')=='http://127.0.0.1:5173']
                    if len(urls)==1:
                        url=urls[0]
                        # Never publish a link until the remote gateway enforces authentication.
                        blocked=c.get(url+'/vietlegal',headers={'ngrok-skip-browser-warning':'1'})
                        if blocked.status_code!=401:raise RuntimeError('Chua xac minh duoc mat khau bao ve. Khong cong bo link.')
                        credentials=json.loads(credentials_path.read_text(encoding='utf-8'))
                        verified=c.get(url+'/backend-api/api/v1/legal/status',auth=(credentials['username'],credentials['password']),headers={'ngrok-skip-browser-warning':'1'})
                        verified.raise_for_status()
                        if verified.json().get('record_count')!=70428:raise RuntimeError('Link demo khong tro dung snapshot.')
                        state.update(state='active',url=url+'/vietlegal',password_required_verified=True)
                        STATE.write_text(json.dumps(state,indent=2),encoding='utf-8')
                        print('Link demo: '+state['url']);print('Tai khoan demo luu trong: '+str(credentials_path));return
                except (httpx.HTTPError,ValueError,KeyError):pass
                time.sleep(1)
        raise RuntimeError('Chua xac minh duoc link demo. Khong cong bo link.')
    except BaseException:
        process.terminate();state['state']='failed';STATE.write_text(json.dumps(state,indent=2),encoding='utf-8');raise
    finally:log.close()


if __name__=='__main__':
    p=argparse.ArgumentParser();mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--configure-auth',action='store_true');mode.add_argument('--check',action='store_true');mode.add_argument('--start',action='store_true')
    a=p.parse_args()
    if a.configure_auth:configure()
    elif a.check:
        binary,agent=readiness()
        print(json.dumps({'application_ready':True,'ngrok_installed':True,'agent_token_configured':agent is not None,'public_link_created':False}))
    else:start()
