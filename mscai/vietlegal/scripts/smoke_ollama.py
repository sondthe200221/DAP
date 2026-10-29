"""Check real Ollama generation through the running VietLegal HTTP API."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5173/backend-api')
    parser.add_argument('--output', type=Path, default=Path('reports/ollama_smoke.json'))
    args = parser.parse_args()
    cases = []
    with httpx.Client(base_url=args.base_url, timeout=180, trust_env=False) as client:
        health = client.get('/health'); health.raise_for_status()
        assert health.json()['generation_mode'] == 'ollama', health.text
        for question, expected in [
            ('Mức phạt vi phạm hợp đồng thương mại tối đa là bao nhiêu?', 'answered'),
            ('Tra cứu Án lệ 99/2099/AL', 'no_evidence'),
            ('Thời tiết ngày mai?', 'out_of_scope'),
        ]:
            started = perf_counter()
            response = client.post('/api/v1/legal/chat', json={'message': question})
            response.raise_for_status()
            answer = response.json()['answer']
            cases.append({'question': question, 'expected': expected,
                'actual': answer['status'], 'seconds': round(perf_counter()-started, 2),
                'answer': answer['answer'], 'audit': answer['audit'],
                'sources': [{'id': row['id'], 'title': row['article_title']}
                            for row in answer['evidence'].values()]})
        started = perf_counter()
        response = client.post('/api/v1/legal/chat/stream', json={
            'message': 'Tra cứu Án lệ 44/2021/AL'})
        response.raise_for_status()
        results = [json.loads(block.split('data: ', 1)[1])
                   for block in response.text.split('\n\n') if block.startswith('event: result\n')]
        stream = {'seconds': round(perf_counter()-started, 2),
            'done': 'event: done' in response.text,
            'status': results[0]['answer']['status'] if results else None,
            'answer': results[0]['answer']['answer'] if results else None}
    report = {'health': health.json(), 'cases': cases, 'sse': stream,
              'legal_correctness_verified': False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    assert all(case['actual'] == case['expected'] for case in cases), report
    assert cases[0]['audit']['l1']['passed'], report
    assert stream['done'] and stream['status'] == 'answered', report
    print(json.dumps({'cases': [{k: c[k] for k in ('actual', 'seconds')} for c in cases],
                      'sse_status': stream['status'], 'sse_seconds': stream['seconds']}))


if __name__ == '__main__':
    main()
