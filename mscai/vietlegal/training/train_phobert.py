"""Train one local PhoBERT head from reviewed data with explicit train/validation/test splits."""
import argparse
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from data_prep.validate_dataset import validate
from vietlegal.evaluation import validate_splits
from vietlegal.retrieval import read_records
from training.cloud_support import resolve_resume

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--task',choices=['classifier','reranker','nli'],required=True)
    p.add_argument('--dataset',type=Path,required=True); p.add_argument('--base-model',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True); p.add_argument('--reserved',type=Path,nargs='+',required=True)
    p.add_argument('--records',type=Path,default=Path('data/processed/records.jsonl')); p.add_argument('--epochs',type=int,default=3)
    p.add_argument('--resume',action='store_true')
    args=p.parse_args(); rows=read_records(args.dataset)
    questions=validate(rows,args.task,{r['id'] for r in read_records(args.records)})
    split_questions={name:[q for q,r in zip(questions,rows) if r.get('split')==name] for name in ['train','validation','test']}
    validate_splits({**split_questions,**{str(path):read_records(path) for path in args.reserved}})
    if any(r.get('split') not in {'train','validation','test'} for r in rows): raise ValueError('Assign explicit splits before training')
    train=[r for r in rows if r['split']=='train']; val=[r for r in rows if r['split']=='validation']
    if not train or not val: raise ValueError('Need train and validation; never use pilot for validation')
    resume=resolve_resume(args.output,args.resume)
    import torch
    import numpy as np
    from datasets import Dataset
    from transformers import AutoTokenizer,AutoModelForSequenceClassification,Trainer,TrainingArguments,set_seed
    from underthesea import word_tokenize
    set_seed(42)
    labels={'classifier':['business','commerce','precedent','out_of_scope'],
            'nli':['entailment','contradiction','neutral'],'reranker':['score']}[args.task]
    tokenizer=AutoTokenizer.from_pretrained(str(args.base_model),local_files_only=True)
    model=AutoModelForSequenceClassification.from_pretrained(str(args.base_model),num_labels=len(labels),
        id2label=dict(enumerate(labels)),label2id={v:k for k,v in enumerate(labels)},local_files_only=True)
    def encode(row):
        first=row['premise'] if args.task=='nli' else row['question']
        second=row.get('hypothesis') if args.task=='nli' else row.get('document') if args.task=='reranker' else None
        tokens=tokenizer(word_tokenize(first,format='text'),word_tokenize(second,format='text') if second else None,
                         truncation=True,padding='max_length',max_length=256)
        tokens['labels']=float(row['label']) if args.task=='reranker' else labels.index(row['label'])
        return tokens
    def compute(pred):
        logits,target=pred
        if args.task=='reranker': return {'mse':float(np.mean((logits.reshape(-1)-target)**2))}
        guess=logits.argmax(-1); f1=[]
        for i in range(len(labels)):
            tp=np.sum((guess==i)&(target==i)); fp=np.sum((guess==i)&(target!=i)); fn=np.sum((guess!=i)&(target==i))
            f1.append(float(2*tp/max(1,2*tp+fp+fn)))
        return {'macro_f1':float(np.mean(f1)),'accuracy':float(np.mean(guess==target))}
    settings=TrainingArguments(output_dir=str(args.output),num_train_epochs=args.epochs,
        per_device_train_batch_size=4,per_device_eval_batch_size=4,eval_strategy='epoch',save_strategy='steps',save_steps=25,save_total_limit=2,
        report_to='none',seed=42,logging_steps=10)
    trainer=Trainer(model=model,args=settings,train_dataset=Dataset.from_list([encode(r) for r in train]),
                    eval_dataset=Dataset.from_list([encode(r) for r in val]),compute_metrics=compute)
    if torch.cuda.is_available(): torch.cuda.reset_peak_memory_stats()
    start=time.perf_counter(); trainer.train(resume_from_checkpoint=resume); measured=trainer.evaluate()
    trainer.save_model(str(args.output)); tokenizer.save_pretrained(str(args.output))
    (args.output/'training_report.json').write_text(json.dumps({'task':args.task,'seconds':time.perf_counter()-start,
        'peak_vram_bytes':torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None,
        'metrics':measured,'history':trainer.state.log_history},indent=2),encoding='utf-8')
