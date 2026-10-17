"""Review and split gates before training."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.evaluation import validate_splits

LABELS={'classifier':{'business','commerce','precedent','out_of_scope'},
        'nli':{'entailment','contradiction','neutral'},'reranker':{0,1}}

def validate(rows,task,corpus_ids):
    if not rows: raise ValueError('Empty dataset')
    for row in rows:
        if not row.get('reviewed') or not row.get('reviewer'):
            raise ValueError('Training requires recorded review, including every legal trap')
        if task in LABELS and row.get('label') not in LABELS[task]: raise ValueError('Invalid label')
        if set(row.get('evidence_ids',[]))-corpus_ids: raise ValueError('Unknown evidence id')
        if row.get('is_known_trap') and task=='nli' and row.get('split')=='train':
            raise ValueError('Known NLI traps reserved for evaluation')
        required={'classifier':['question'],'reranker':['question','document'], 'nli':['premise','hypothesis'], 'sft':['messages']}[task]
        if any(not row.get(k) for k in required): raise ValueError('Missing task fields')
        if task=='sft' and (not isinstance(row['messages'],list) or not any(x.get('role')=='assistant' for x in row['messages'])):
            raise ValueError('Invalid ChatML messages')
    return [{'question':r.get('question') or r.get('hypothesis') or next((m['content'] for m in r.get('messages',[]) if m['role']=='user'),'')} for r in rows]
