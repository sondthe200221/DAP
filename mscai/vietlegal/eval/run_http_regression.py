"""Evaluate frozen suites through the serving UI proxy, without a second model process."""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_snapshot
from eval.run_enterprise_evaluation import run
ROOT=Path(__file__).resolve().parents[1]

def main(output):
    output=Path(output).resolve()
    if output.exists():raise FileExistsError('Choose a new output directory')
    rows,config,_=load_snapshot()
    with httpx.Client(base_url='http://127.0.0.1:5273/backend-api',trust_env=False,timeout=180) as client:
        status=client.get('/api/v1/legal/status');status.raise_for_status()
        assert status.json()['record_count']==len(rows)
        def answer(question,top_k,filters):
            response=client.post('/api/v1/legal/chat',json={'message':question,'top_k':top_k,'filters':filters})
            response.raise_for_status();return response.json()['answer']
        engine=SimpleNamespace(records=rows,config=config,mode=status.json()['retrieval_mode'],answer=answer)
        for suite,label in [('enterprise_68.v2.diagnostic','main'),('enterprise_followup20.v1.diagnostic','followup'),
                            ('enterprise_cpu_fresh22.v1.diagnostic','previous_fresh')]:
            target=output/f'{label}_evaluation.json'
            run(ROOT/'eval'/f'{suite}.jsonl',target,engine=engine,measure_raw=False)
            value=json.loads(target.read_text(encoding='utf-8'))
            value.update(transport='real HTTP through Next.js proxy',backend_startup_measured=False)
            value['startup_ms']=None
            target.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,required=True)
    main(parser.parse_args().output_dir)
