"""Evaluate frozen suites through the serving UI proxy, without a second model process."""
import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_snapshot
from eval.run_enterprise_evaluation import run
ROOT=Path(__file__).resolve().parents[1]

def main(output,prefer_by_date=False,config_path=None,base_url='http://127.0.0.1:5273/backend-api',allow_rebound_corpus=False):
    output=Path(output).resolve()
    if output.exists():raise FileExistsError('Choose a new output directory')
    config_path=Path(config_path or os.environ.get('VIETLEGAL_CONFIG',ROOT/'config.yaml')).resolve()
    os.environ['VIETLEGAL_CONFIG']=str(config_path)
    rows,config,_=load_snapshot()
    with httpx.Client(base_url=base_url,trust_env=False,timeout=180) as client:
        status=client.get('/api/v1/legal/status');status.raise_for_status()
        assert status.json()['record_count']==len(rows)
        assert status.json()['retrieval_mode']==config['retrieval']['mode'], 'Serving profile differs from evaluation config'
        assert status.json()['generation_mode']==config['generation']['mode'], 'Serving generator differs from evaluation config'
        def answer(question,top_k,filters):
            response=client.post('/api/v1/legal/chat',json={'message':question,'top_k':top_k,'filters':filters,'prefer_by_date':prefer_by_date})
            response.raise_for_status();return response.json()['answer']
        engine=SimpleNamespace(records=rows,config=config,mode=status.json()['retrieval_mode'],answer=answer)
        for suite,label in [('enterprise_68.v2.diagnostic','main'),('enterprise_followup20.v1.diagnostic','followup'),
                            ('enterprise_cpu_fresh22.v1.diagnostic','previous_fresh')]:
            target=output/f'{label}_evaluation.json'
            run(ROOT/'eval'/f'{suite}.jsonl',target,engine=engine,measure_raw=False,config_path=config_path,allow_rebound_corpus=allow_rebound_corpus)
            value=json.loads(target.read_text(encoding='utf-8'))
            value.update(transport='real HTTP through Next.js proxy',backend_startup_measured=False,request_prefer_by_date=prefer_by_date)
            value['startup_ms']=None
            target.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--config',type=Path)
    parser.add_argument('--base-url',default='http://127.0.0.1:5273/backend-api')
    parser.add_argument('--rebind-corpus',action='store_true',help='Verify every frozen reference against the imported serving snapshot')
    parser.add_argument('--date-preference',dest='prefer_by_date',action='store_true')
    parser.add_argument('--no-date-preference',dest='prefer_by_date',action='store_false')
    parser.set_defaults(prefer_by_date=False)
    args=parser.parse_args();main(args.output_dir,args.prefer_by_date,args.config,args.base_url,args.rebind_corpus)
