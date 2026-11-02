"""Confirm selected fresh routing failures through the running app, sequentially."""
import json
from pathlib import Path
from time import perf_counter
import httpx

ROOT = Path(__file__).resolve().parent
BASE = 'http://127.0.0.1:5173/backend-api'


def main():
    seeds = json.loads((ROOT / 'classification_probes.json').read_text(encoding='utf-8'))
    selected = ['C01', 'C13', 'C16', 'C30', 'N04', 'N10']
    rows = {r['id']: r for r in seeds['cases']}
    target = ROOT / 'live_routing.jsonl'
    with target.open('x', encoding='utf-8') as output, httpx.Client(base_url=BASE, trust_env=False, timeout=180) as c:
        status = c.get('/api/v1/legal/status'); status.raise_for_status()
        s = status.json()
        assert s['retrieval_mode'] == 'cpu_hybrid' and s['generation_model'] == 'qwen2.5:7b'
        assert s['cpu_reranker']['accented_only'] is False
        for name in selected:
            case = rows[name]
            start = perf_counter()
            r = c.post('/api/v1/legal/chat', json={'message': case['question'], 'top_k': 5})
            r.raise_for_status()
            answer = r.json()['answer']
            value = {'id': name, 'request': case, 'elapsed_ms': (perf_counter() - start) * 1000, 'answer': answer}
            output.write(json.dumps(value, ensure_ascii=False) + '\n'); output.flush()
            print(json.dumps({'id': name, 'expected': case['expected'], 'actual_scope': answer['scope'],
                              'status': answer['status'], 'evidence_count': len(answer['evidence']),
                              'elapsed_ms': round(value['elapsed_ms'])}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
