"""Audit saved accepted answers against their original cited excerpts, no regeneration."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.audit import audit_claims
from vietlegal.cpu_nli import CpuNliAuditor

ROOT=Path(__file__).resolve().parents[1]


def main(config_path,output):
    config=yaml.safe_load(config_path.read_text(encoding='utf-8'))['nli']
    config['model_path']=str((config_path.parent/config['model_path']).resolve())
    model=CpuNliAuditor(config);results=[]
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as f:
        for path in sorted((ROOT/'reports/gpu_hybrid_20261102/qa').glob('*evaluation.json')):
            suite=json.loads(path.read_text(encoding='utf-8'))
            for row in suite['results']:
                if row['status']!='answered':continue
                # The saved excerpt list preserves the original E1/E2/... order.
                evidence={f'E{i}':e for i,e in enumerate(row['evidence_excerpts'],1)}
                start=perf_counter();audit=audit_claims(row['answer'],evidence,model,config)
                result={'id':row['id'],'question':row['question'],'original_answer':row['answer'],
                        'original_l1':row['audit']['l1'],'l2':audit,'elapsed_ms':round((perf_counter()-start)*1000,2)}
                f.write(json.dumps(result,ensure_ascii=False)+'\n');f.flush();results.append(result)
                print(row['id']+': '+audit['decision'],flush=True)
    summary={'answers':len(results),'decisions':dict(Counter(r['l2']['decision'] for r in results)),
             'known_reversed_deposit_case':next(r['l2']['decision'] for r in results if r['id']=='enterprise-v1-067'),
             'regeneration_performed':False,'independent_legal_gold':False}
    output.with_suffix('.summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.config.resolve(),a.output.resolve())
