"""Exercise the thin API and signed worker with real PG/Qdrant data, without cloud credentials.

The Gradio network/GPU is deliberately substituted, not claimed as cloud acceptance.
Source-reader checks make no generation requests and consume no HF GPU quota.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import sys
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def check(output):
    from vietlegal.settings import load_environment
    load_environment()
    os.environ['VIETLEGAL_CONFIG'] = str(ROOT/'config.cloud-free.yaml')
    os.environ['VIETLEGAL_SPACE_SECRET'] = secrets.token_urlsafe(32)
    from vietlegal.api import load_pipeline
    from vietlegal.space_worker import SpaceWorker
    from vietlegal.cloud_api import create_app, engine
    from vietlegal import space_rpc
    from fastapi.testclient import TestClient
    print('Loading verified PostgreSQL/Qdrant snapshot for the heavy worker...', flush=True)
    pipeline = load_pipeline()
    rpc_counts = {}

    def no_gpu(payload):
        raise AssertionError('Source-reader acceptance must not call generation')

    worker = SpaceWorker(lambda: pipeline, no_gpu)
    # Warm heavy resources before substituting the checker HTTP clients.
    _ = worker.source_app
    class Client:
        def submit(self, wire, signature, api_name):
            if api_name != '/rpc':
                raise ValueError('Unexpected endpoint')
            operation = json.loads(wire)['operation']
            rpc_counts[operation] = rpc_counts.get(operation, 0)+1
            value = worker.handle(wire, signature)
            return SimpleNamespace(result=lambda **kwargs: value, cancel=lambda: None)

    app = create_app()
    def test_client(*args, **kwargs):
        return TestClient(app, base_url='http://cloud-bridge-test')

    from scripts import check_document_reader, check_document_changes, check_provision_annotations
    from scripts import check_guidance_reader, check_controlled_mix, check_text_search
    outcomes = []
    output.mkdir(parents=True, exist_ok=True)
    # A local ASGI boundary substitutes only network transport; existing source gates are unchanged.
    with patch.object(space_rpc, 'space_client', return_value=Client()), patch('httpx.Client', test_client):
        for name, function in [('documents', check_document_reader.check), ('changes', check_document_changes.check),
                               ('instructions', check_provision_annotations.check), ('guidance', check_guidance_reader.check),
                               ('mix', check_controlled_mix.check), ('text_search', check_text_search.check)]:
            started = perf_counter()
            result = function('http://cloud-bridge-test')
            result['transport'] = 'thin API ASGI -> signed loopback RPC -> real source worker; HF not deployed'
            row = {'name': name, 'passed': True, 'seconds': round(perf_counter()-started, 2), 'result': result}
            (output/(name+'.json')).write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding='utf-8')
            outcomes.append({k: v for k, v in row.items() if k != 'result'})
            print(json.dumps(outcomes[-1]), flush=True)
        # Thin backend has no corpus/model; worker holds those separately in production.
        thin = engine()
        if hasattr(thin, 'records'):
            raise AssertionError('Thin backend unexpectedly contains the corpus')
    total = 0
    for name in ('documents', 'changes', 'instructions', 'guidance', 'mix', 'text_search'):
        row = json.loads((output/(name+'.json')).read_text(encoding='utf-8'))['result']
        total += row.get('checks_passed', len(row.get('checks', [])))
    report = {'passed': True, 'checks_passed': total, 'outcomes': outcomes, 'rpc_counts': rpc_counts,
              'thin_backend_contains_corpus': False, 'cloud_gpu_tested': False,
              'gradio_network_tested': False, 'source_store': 'local isolated PostgreSQL/Qdrant',
              'text_search': 'rebuildable ephemeral cache; PostgreSQL remains authoritative'}
    (output/'summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, default=ROOT/'reports/upgrade/cloud-bridge')
    print(json.dumps(check(p.parse_args().output), ensure_ascii=False, indent=2))
