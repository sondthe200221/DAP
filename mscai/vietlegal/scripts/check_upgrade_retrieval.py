"""Frozen 110-case retrieval diagnostic through the running authenticated API."""
import json
from hashlib import sha256
from pathlib import Path
import statistics
import sys
from time import perf_counter
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.evaluation import metrics,normalize_question
from vietlegal.pipeline import eligible_evidence

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1];cases=[];digests={}
    for name in ('enterprise_68.v2.diagnostic','enterprise_followup20.v1.diagnostic','enterprise_cpu_fresh22.v1.diagnostic'):
        path=root/'eval'/(name+'.jsonl');digest=sha256(path.read_bytes()).hexdigest()
        manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
        if digest!=manifest['question_sha256'] or digest!=path.with_suffix('.sha256').read_text().strip():raise ValueError('Frozen diagnostic modified')
        digests[name]=digest;cases.extend(json.loads(line) for line in path.read_text(encoding='utf-8').splitlines())
    questions=[normalize_question(c['question']) for c in cases]
    if len(set(questions))!=len(questions):raise ValueError('Duplicate diagnostic questions')
    output=root/'reports/upgrade/retrieval-110.json';results=[]
    with httpx.Client(base_url='http://127.0.0.1:8123',timeout=180,trust_env=False) as client:
        client.post('/api/v2/auth/login',json=json.loads((root/'data/runtime/demo-access.json').read_text())).raise_for_status()
        known={}
        for case in cases:
            for ref in case['references']:
                if ref['id'] not in known:
                    r=client.get('/api/v1/legal/records/'+ref['id']);r.raise_for_status();known[ref['id']]=r.json()
                row=known[ref['id']]
                if not eligible_evidence(row) or sha256(row['content'].encode()).hexdigest()!=ref['content_sha256'] or ref['reference_excerpt'] not in row['content']:
                    raise ValueError('Reference content changed; cannot score this diagnostic')
        for i,case in enumerate(cases):
            started=perf_counter();r=client.post('/api/v2/admin/retrieval-check',json={'query':case['question'],'filters':case['filters']});r.raise_for_status();v=r.json()
            ids=[r['id'] for r in v['evidence'].values()]
            result={'id':case['id'],'question':case['question'],'expected_scope':case['scope'],'actual_scope':v['scope'],
                    'status':v['status'],'retrieved_ids':ids,'relevant_ids':case['relevant_ids'],
                    'metrics':metrics(ids,case['relevant_ids']) if case['relevant_ids'] else None,
                    'seconds':round(perf_counter()-started,3),'trace':v['retrieval_trace']}
            results.append(result)
            output.write_text(json.dumps({'diagnostic_only':True,'question_hashes':digests,'results':results},ensure_ascii=False,indent=2),encoding='utf-8')
            if (i+1)%10==0:print(f'Retrieval diagnostic: {i+1}/{len(cases)}',flush=True)
    scored=[r for r in results if r['metrics'] is not None];latencies=sorted(r['seconds'] for r in results)
    summary={'total_cases':len(results),'scored_retrieval_cases':len(scored),
             'recall_at_5':statistics.mean(r['metrics']['recall'] for r in scored),
             'mrr_at_5':statistics.mean(r['metrics']['mrr'] for r in scored),
             'p50_seconds':statistics.median(latencies),'p95_seconds':latencies[int(.95*(len(latencies)-1))],
             'reference_hashes_verified':True,'independent_expert_review':False,'llm_answer_quality_measured':False}
    output.write_text(json.dumps({'diagnostic_only':True,'summary':summary,'question_hashes':digests,'results':results},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary))
