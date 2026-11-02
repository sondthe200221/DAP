"""Run existing source-reader acceptance gates against the live Hybrid profile."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import check_document_reader,check_document_changes,check_provision_annotations
from scripts import check_guidance_reader,check_controlled_mix,check_text_search


def main(base,output):
    output.mkdir(parents=True,exist_ok=True)
    with httpx.Client(trust_env=False,timeout=180) as c:
        r=c.get(base+'/api/v1/legal/status');r.raise_for_status();status=r.json()
    if status['retrieval_mode']!='cpu_hybrid' or status['generation_mode']!='ollama':
        raise ValueError('Feature acceptance requires the serving Hybrid + Qwen profile')
    outcomes=[]
    for name,check in [('documents',check_document_reader.check),('changes',check_document_changes.check),
        ('instructions',check_provision_annotations.check),('guidance',check_guidance_reader.check),
        ('mix',check_controlled_mix.check),('text_search',check_text_search.check)]:
        started=perf_counter()
        try:
            result=check(base)
            outcome={'name':name,'passed':True,'elapsed_seconds':round(perf_counter()-started,2),'result':result}
        except Exception as error:
            outcome={'name':name,'passed':False,'elapsed_seconds':round(perf_counter()-started,2),
                'error_type':type(error).__name__,'error':str(error)}
        with (output/f'{name}.json').open('x',encoding='utf-8') as f:
            json.dump(outcome,f,ensure_ascii=False,indent=2)
        outcomes.append({k:v for k,v in outcome.items() if k!='result'})
        print(json.dumps(outcomes[-1],ensure_ascii=False),flush=True)
    with (output/'summary.json').open('x',encoding='utf-8') as f:
        json.dump({'serving_status':status,'outcomes':outcomes,'passed':all(o['passed'] for o in outcomes)},f,ensure_ascii=False,indent=2)
    if not all(o['passed'] for o in outcomes):raise SystemExit(1)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-url',default='http://127.0.0.1:5173/backend-api')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.base_url.rstrip('/'),a.output)
