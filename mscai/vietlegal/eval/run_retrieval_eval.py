"""Evaluate supplied labels; unreviewed drafts are diagnostic only."""
import argparse
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_pipeline
from vietlegal.retrieval import read_records
from vietlegal.evaluation import metrics, file_hash

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--questions',type=Path,required=True)
    p.add_argument('--allow-unreviewed',action='store_true'); p.add_argument('--output',type=Path,required=True)
    args=p.parse_args(); questions=read_records(args.questions)
    lock=args.questions.with_suffix('.sha256')
    if lock.exists() and lock.read_text().strip()!=file_hash(args.questions): raise ValueError('Holdout hash changed')
    if not args.allow_unreviewed and any(not q.get('reviewed') for q in questions):
        raise ValueError('Questions are not reviewed; --allow-unreviewed is for diagnostics only')
    engine=load_pipeline(); known={r['id'] for r in engine.records}; results=[]
    for q in questions:
        relevant=set(q.get('relevant_ids',[]))
        if not relevant: continue
        if relevant-known: raise ValueError('Ground truth references missing records')
        start=time.perf_counter(); hits=engine.search(q['question'],5)
        results.append({'id':q['id'],**metrics([r['id'] for r in hits],relevant),
                        'latency_ms':1000*(time.perf_counter()-start),'retrieved_ids':[r['id'] for r in hits]})
    if not results: raise ValueError('No retrieval questions to evaluate')
    output={'mode':engine.mode,'exact_precedent_lookup':True,'tokenizer':engine.config['retrieval']['tokenizer'],
            'diagnostic_only':any(not q.get('reviewed') for q in questions),
            'question_sha256':file_hash(args.questions),'count':len(results),
            'recall_at_5':sum(r['recall'] for r in results)/len(results),
            'mrr_at_5':sum(r['mrr'] for r in results)/len(results),'results':results}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in output.items() if k!='results'}))
