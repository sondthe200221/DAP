"""Supervise the local backend and UI; never stop processes we did not start."""
import argparse
import hashlib
from importlib.util import find_spec
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import webbrowser

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT.parent / 'src' / 'ui'


def free_port(port):
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1', port))
        except OSError:
            raise RuntimeError(f'Port {port} is in use. Stop the existing app yourself or choose another port.')


def preflight(config_path):
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    for field in ('records', 'manifest'):
        if not (config_path.parent / config['data'][field]).is_file():
            raise RuntimeError('Corpus missing. Run setup.ps1 -DatasetRoot <folder containing both datasets>.')
    retrieval=config['retrieval']
    cpu_needed=retrieval['mode'] in {'cpu_dense','cpu_hybrid'} or retrieval.get('cpu_reranker',{}).get('enabled')
    if cpu_needed and find_spec('fastembed') is None:
        raise RuntimeError('CPU retrieval dependency missing. Run setup.ps1 to install the cpu-retrieval extra.')
    assets=[]
    if retrieval['mode'] in {'cpu_dense','cpu_hybrid'}:
        assets += [Path(retrieval['cpu_dense']['model_path'])/'artifact_manifest.json',
                   Path(retrieval['cpu_dense']['index_path'])/'index_manifest.json']
    if retrieval.get('cpu_reranker',{}).get('enabled'):
        assets.append(Path(retrieval['cpu_reranker']['model_path'])/'artifact_manifest.json')
    if any(not (config_path.parent/asset).is_file() for asset in assets):
        raise RuntimeError('CPU model/index missing. Run setup.ps1; assets are prepared once before local-only runtime.')
    nli=config.get('nli',{})
    if nli.get('enabled') and nli.get('backend')=='onnx_cpu':
        artifact=config_path.parent/nli['model_path']/'artifact_manifest.json'
        if not artifact.is_file():raise RuntimeError('NLI artifact missing. Run scripts/prepare_nli_assets.py for the configured precision and directory.')
        if hashlib.sha256(artifact.read_bytes()).hexdigest()!=nli.get('artifact_sha256'):
            raise RuntimeError('NLI manifest does not match the pinned config.')
    node = shutil.which('node')
    if not node:
        raise RuntimeError('Node.js is missing. Install Node.js LTS, then reopen the terminal.')
    next_cli = UI / 'node_modules' / 'next' / 'dist' / 'bin' / 'next'
    if not next_cli.is_file():
        raise RuntimeError(f'UI dependencies missing. Run npm ci in {UI}')
    return config, node, next_cli


def wait_http(url, process, timeout=120):
    deadline = time.monotonic() + timeout
    with httpx.Client(trust_env=False, timeout=httpx.Timeout(timeout,connect=2)) as client:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f'Process exited before becoming ready: {url}. See data/runtime/*.log')
            try:
                response = client.get(url)
                if response.status_code == 200:
                    return response
            except httpx.HTTPError:
                pass
            time.sleep(.3)
    raise RuntimeError(f'Startup timed out: {url}. See data/runtime/*.log')


def stop_owned(process):
    if process.poll() is not None:
        return
    if os.name == 'nt':
        # next dev/start can create workers. Only this child's process tree is stopped.
        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW, check=False)
    else:
        import signal
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)


def smoke(base_url):
    checks = []
    with httpx.Client(base_url=base_url, trust_env=False, timeout=30) as client:
        response = client.get('/vietlegal'); response.raise_for_status()
        assert 'VietLegal' in response.text
        response = client.get('/backend-api/api/v1/legal/status'); response.raise_for_status()
        status = response.json()
        assert status['searchable_record_count'] > 0
        for question, expected in [
            ('Mức phạt vi phạm hợp đồng thương mại tối đa là bao nhiêu?', 'evidence_only'),
            ('Tra cứu Án lệ 44/2021/AL', 'evidence_only'),
            ('Tra cứu Án lệ 99/2099/AL', 'no_evidence'),
            ('Thời tiết ngày mai?', 'out_of_scope'),
            ('Công ty sa thải người lao động có đúng không?', 'evidence_only' if 'labor' in status['scope'] else 'no_evidence'),
            ('Khai khống thuế bị phạt như thế nào?', 'evidence_only' if 'tax' in status['scope'] else 'no_evidence'),
        ]:
            response = client.post('/backend-api/api/v1/legal/chat', json={'message': question})
            response.raise_for_status(); answer = response.json()['answer']
            assert answer['status'] == expected, (question, answer['status'])
            if question.startswith('Khai khống thuế') and 'tax' in status['scope']:
                evidence=list(answer['evidence'].values())
                assert evidence and all(str(row['metadata'].get('topic_number'))=='33' for row in evidence)
                # Source expansion can change rank one. Keep a substantive top-five
                # check without requiring the old, historically applicable statute first.
                assert any((row['law_id'],row['article']) in {
                    ('38/2019/QH14','Điều 33.4.LQ.142'),('108/2025/QH15','Điều 45')}
                    and 'khai sai' in row['content'].casefold() for row in evidence)
            checks.append({'question': question, 'expected': expected, 'actual': answer['status'],
                           'sources':[{'law_id':row['law_id'],'article':row['article']} for row in answer['evidence'].values()]})
        response = client.post('/backend-api/api/v1/legal/chat/stream', json={'message': 'Tra cứu Án lệ 44/2021/AL'})
        response.raise_for_status()
        assert 'event: result' in response.text and 'event: done' in response.text
        response = client.get('/backend-api/api/v1/legal/records/official-precedent-44-2021-al')
        response.raise_for_status(); assert response.json()['metadata']['precedent_verification'] == 'verified'
    report = {'status': status, 'transport': 'real HTTP through Next.js proxy', 'checks': checks,
              'sse': 'passed', 'source_detail': 'passed', 'generation_model_execution_tested': False,
              'retrieval_models_execution_tested':status['retrieval_mode'] in {'cpu_dense','cpu_hybrid'}}
    (ROOT / 'reports' / 'product_smoke.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PASS: UI, proxy, source detail, SSE and 6 user scenarios.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument('--config', type=Path)
    profile.add_argument('--cpu', action='store_true', help='BM25 and source excerpts only; no model execution')
    parser.add_argument('--backend-port', type=int, default=8023)
    parser.add_argument('--ui-port', type=int, default=5173)
    parser.add_argument('--dev', action='store_true', help='Use development server instead of production build')
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--check', action='store_true', help='Check setup without starting any service')
    parser.add_argument('--smoke', action='store_true', help='Start, run HTTP acceptance checks, then stop owned services')
    args = parser.parse_args()
    config_path = (ROOT/'config.bm25.yaml' if args.cpu else args.config or ROOT/'config.yaml').resolve()
    config, node, next_cli = preflight(config_path)
    for port in (args.backend_port, args.ui_port):
        if not 1024 <= port <= 65535: raise ValueError('Ports must be in 1024..65535')
        free_port(port)
    if args.backend_port == args.ui_port: raise ValueError('Backend and UI ports must differ')
    if args.smoke and config['generation']['mode'] != 'extractive':
        raise ValueError('This smoke suite requires the no-model extractive profile.')
    if args.check:
        print('Ready: corpus, Python, Node.js, UI dependencies and free ports. No model execution required.')
        return
    env = {**os.environ, 'VIETLEGAL_CONFIG': str(config_path),
           'BACKEND_BASE_URL': f'http://127.0.0.1:{args.backend_port}', 'NEXT_TELEMETRY_DISABLED': '1',
           'PORT': str(args.ui_port), 'HOSTNAME': '127.0.0.1'}
    runtime = ROOT / 'data' / 'runtime'; runtime.mkdir(parents=True, exist_ok=True)
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {'start_new_session': True}
    children = []; handles = []
    try:
        digest = hashlib.sha256()
        source_files = [path for folder in ('app', 'lib') for path in (UI / folder).rglob('*') if path.is_file()]
        source_files += [UI / name for name in ('package-lock.json', 'next.config.mjs', 'tsconfig.json')]
        for path in sorted(source_files):
            digest.update(str(path.relative_to(UI)).encode()); digest.update(path.read_bytes())
        fingerprint = runtime / 'ui-build.sha256'
        build_current = (UI / '.next' / 'BUILD_ID').is_file() and fingerprint.is_file() and fingerprint.read_text() == digest.hexdigest()
        if not args.dev and not build_current:
            print('Building UI once. Log: data/runtime/build.log', flush=True)
            with (runtime / 'build.log').open('w', encoding='utf-8') as log:
                completed = subprocess.run([node, str(next_cli), 'build'], cwd=UI, env=env,
                                           stdout=log, stderr=subprocess.STDOUT, **flags)
            if completed.returncode: raise RuntimeError('UI build failed. See data/runtime/build.log')
            fingerprint.write_text(digest.hexdigest())
        if args.dev:
            ui_command = [node, str(next_cli), 'dev', '--hostname', '127.0.0.1', '--port', str(args.ui_port)]
        else:
            standalone = UI / '.next' / 'standalone'
            if not (standalone / 'server.js').is_file():
                raise RuntimeError('Standalone UI bundle missing. Rebuild with npm run build.')
            shutil.copytree(UI / '.next' / 'static', standalone / '.next' / 'static', dirs_exist_ok=True)
            if (UI / 'public').is_dir(): shutil.copytree(UI / 'public', standalone / 'public', dirs_exist_ok=True)
            ui_command = [node, str(standalone / 'server.js')]
        for name, command, cwd in [
            ('backend', [sys.executable, '-m', 'uvicorn', 'vietlegal.api:app', '--host', '127.0.0.1', '--port', str(args.backend_port)], ROOT),
            ('ui', ui_command, UI),
        ]:
            log = (runtime / f'{name}.log').open('w', encoding='utf-8'); handles.append(log)
            children.append(subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, **flags))
        wait_http(env['BACKEND_BASE_URL'] + '/health', children[0])
        ui_url = f'http://127.0.0.1:{args.ui_port}'
        wait_http(ui_url + '/vietlegal', children[1])
        wait_http(ui_url + '/backend-api/health', children[1])
        print(f'VietLegal ready: {ui_url}/vietlegal\nMode: {config["generation"]["mode"]}. Ctrl+C stops only these services.', flush=True)
        if args.smoke:
            smoke(ui_url)
            return
        if not args.no_browser: webbrowser.open(ui_url + '/vietlegal')
        while all(child.poll() is None for child in children): time.sleep(.5)
        raise RuntimeError('A service exited. See data/runtime/backend.log and ui.log')
    finally:
        for process in reversed(children): stop_owned(process)
        for handle in handles: handle.close()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nVietLegal stopped.')
    except Exception as error:
        print(f'ERROR: {error}', file=sys.stderr)
        sys.exit(1)
