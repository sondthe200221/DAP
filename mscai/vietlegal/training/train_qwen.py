"""Run on a supported CUDA/Unsloth environment after data review. No automatic export/publication."""
import argparse
from pathlib import Path
import sys
import json
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from data_prep.validate_dataset import validate
from vietlegal.evaluation import validate_splits
from vietlegal.retrieval import read_records
from training.cloud_support import resolve_resume

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',type=Path,required=True);p.add_argument('--base-model',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--reserved',type=Path,nargs='+',required=True)
    p.add_argument('--records',type=Path,default=Path('data/processed/records.jsonl'))
    p.add_argument('--resume',action='store_true');args=p.parse_args()
    rows=read_records(args.dataset); questions=validate(rows,'sft',{r['id'] for r in read_records(args.records)})
    split_questions={name:[q for q,r in zip(questions,rows) if r.get('split')==name] for name in ['train','validation','test']}
    validate_splits({**split_questions,**{str(path):read_records(path) for path in args.reserved}})
    resume=resolve_resume(args.output,args.resume)
    if any(r.get('split') not in {'train','validation','test'} for r in rows): raise ValueError('Explicit splits required')
    import torch
    if not torch.cuda.is_available(): raise RuntimeError('QLoRA requires supported CUDA environment')
    from unsloth import FastLanguageModel
    from datasets import Dataset
    from trl import SFTTrainer,SFTConfig
    model,tokenizer=FastLanguageModel.from_pretrained(model_name=str(args.base_model),max_seq_length=2048,load_in_4bit=True,local_files_only=True)
    model=FastLanguageModel.get_peft_model(model,r=16,target_modules=['q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj'],
                                         lora_alpha=16,lora_dropout=0,bias='none',use_gradient_checkpointing='unsloth',random_state=42)
    def samples(split): return Dataset.from_list([{'text':tokenizer.apply_chat_template(r['messages'],tokenize=False,add_generation_prompt=False)} for r in rows if r['split']==split])
    train=samples('train'); val=samples('validation')
    if not len(train) or not len(val): raise ValueError('Train and validation required')
    trainer=SFTTrainer(model=model,processing_class=tokenizer,train_dataset=train,eval_dataset=val,
        args=SFTConfig(output_dir=str(args.output),dataset_text_field='text',max_length=2048,
            per_device_train_batch_size=2,gradient_accumulation_steps=4,num_train_epochs=3,
            eval_strategy='epoch',save_strategy='steps',save_steps=10,save_total_limit=2,
            logging_steps=5,report_to='none',seed=42))
    torch.cuda.reset_peak_memory_stats();start=time.perf_counter();trainer.train(resume_from_checkpoint=resume)
    model.save_pretrained(str(args.output));tokenizer.save_pretrained(str(args.output))
    (args.output/'training_report.json').write_text(json.dumps({'seconds':time.perf_counter()-start,
        'peak_vram_bytes':torch.cuda.max_memory_allocated(),'history':trainer.state.log_history},indent=2))
