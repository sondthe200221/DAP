"""Evaluate the real CPU NLI artifact on reserved textual diagnostic pairs."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.cpu_nli import CpuNliAuditor
from vietlegal.cpu_dense import hash_file

ROOT=Path(__file__).resolve().parents[1]


def main(output,model_path):
    config={'model_path':str(model_path),'artifact_sha256':hash_file(model_path/'artifact_manifest.json'),
            'max_tokens':384,'threads':4,'max_windows':8,'entailment_threshold':.8,'contradiction_threshold':.8}
    model=CpuNliAuditor(config)
    probes=json.loads((ROOT/'reports/phobert_need_20261102/diagnosis.json').read_text(encoding='utf-8'))['nli']['cases']
    rows=[]
    for case in probes:
        claim=case['answer'].replace(' [E1]','')
        start=perf_counter();prediction=model.predict(case['premise'],claim)
        accepted=prediction['label']=='entailment' and prediction['confidence']>=.8
        row={**case,'prediction':prediction,'elapsed_ms':round((perf_counter()-start)*1000,2),
             'accepted':accepted,'expected_accept':case['expected_textual_relation']=='entailment'}
        rows.append(row)
        print(json.dumps({k:row[k] for k in ['id','expected_textual_relation','prediction','elapsed_ms','accepted']},ensure_ascii=False),flush=True)
    result={'config':config,'model':model.manifest,'provider':model.session.get_providers(),
            'training_performed':False,'independent_legal_gold':False,'reserved_not_training':True,'results':rows,
            'false_accepts':[r['id'] for r in rows if r['accepted'] and not r['expected_accept']],
            'false_blocks':[r['id'] for r in rows if not r['accepted'] and r['expected_accept']]}
    with output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--model-path',type=Path,default=ROOT/'models/cpu_nli');a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True);main(a.output,a.model_path.resolve())
