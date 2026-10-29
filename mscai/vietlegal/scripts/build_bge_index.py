"""Build a separate BGE index with durable batch checkpoints; resume with the same command."""
import argparse
import json
import os
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_snapshot,ROOT
from vietlegal.pipeline import eligible_evidence
from vietlegal.cpu_dense import passage_spans,hash_file,snapshot_hash
from vietlegal.bge import verified_bge,BgeEncoder


def build(output,batch_size,num_gpu):
    output=output.resolve()
    if not output.is_relative_to(ROOT/'data'):raise ValueError('Index must be inside profile data')
    if output.exists():raise FileExistsError('Complete index already exists; use a new output')
    stage=output.with_name(output.name+'.building');stage.mkdir(parents=True,exist_ok=True)
    rows,cfg,_=load_snapshot();model_path=Path(cfg['retrieval']['cpu_dense']['model_path'])
    artifact=verified_bge(model_path)
    identity={'snapshot_sha256':snapshot_hash(rows),'model_id':artifact['model_id'],
        'revision':artifact['revision'],'dimension':1024,
        'model_artifact_sha256':hash_file(model_path/'artifact_manifest.json'),
        'input_view':{'header_tokens':64,'body_tokens':256,'overlap_tokens':32,'max_model_tokens':512}}
    state_path=stage/'checkpoint.json'
    if state_path.exists():
        state=json.loads(state_path.read_text())
        if state['identity']!=identity:raise ValueError('Checkpoint belongs to another corpus/model/input view')
    else:
        from tokenizers import Tokenizer
        tokenizer=Tokenizer.from_file(str(model_path/'tokenizer.json'));tokenizer.no_truncation();tokenizer.no_padding()
        count=0
        with (stage/'passages.jsonl').open('w',encoding='utf-8',newline='\n') as passages, (stage/'inputs.jsonl').open('w',encoding='utf-8',newline='\n') as inputs:
            for i,row in enumerate(rows):
                if not eligible_evidence(row):continue
                header=row.get('law_name','')+'\n'+row.get('article_title','')
                offsets=tokenizer.encode(header,add_special_tokens=False).offsets
                if offsets:header=header[:offsets[min(64,len(offsets))-1][1]]
                for start,end in passage_spans(row['content'],tokenizer):
                    text=header+'\n'+row['content'][start:end]
                    if len(tokenizer.encode(text).ids)>512:raise ValueError('BGE input exceeds context')
                    passages.write(json.dumps({'record_index':i,'record_id':row['id'],'start':start,'end':end})+'\n')
                    inputs.write(json.dumps(text,ensure_ascii=False)+'\n');count+=1
                if i%5000==0:print('Chunked',i,'records;',count,'passages',flush=True)
        vectors=np.lib.format.open_memmap(stage/'vectors.npy',mode='w+',dtype=np.float32,shape=(count,1024));vectors.flush();del vectors
        state={'identity':identity,'completed':0,'passages':count,'embedding_seconds':0}
        state_path.write_text(json.dumps(state),encoding='utf-8')
    model=BgeEncoder(artifact,cfg['retrieval']['cpu_dense'].get('base_url','http://127.0.0.1:11434'),num_gpu=num_gpu)
    vectors=np.lib.format.open_memmap(stage/'vectors.npy',mode='r+')
    with (stage/'inputs.jsonl').open(encoding='utf-8') as stream:
        for _ in range(state['completed']):next(stream)
        while state['completed']<state['passages']:
            batch=[json.loads(line) for _,line in zip(range(batch_size),stream)]
            started=perf_counter();values=np.asarray(list(model.embed(batch,batch_size=batch_size)),dtype=np.float32)
            first=state['completed'];vectors[first:first+len(batch)]=values;vectors.flush()
            state['completed']+=len(batch);state['embedding_seconds']+=perf_counter()-started
            temp=state_path.with_suffix('.tmp');temp.write_text(json.dumps(state),encoding='utf-8');os.replace(temp,state_path)
            if first==0 or state['completed']%512<batch_size:
                rate=state['completed']/max(state['embedding_seconds'],.001)
                print(f"Embedded {state['completed']}/{state['passages']}; {rate:.2f} passages/s",flush=True)
    del vectors
    manifest={**identity,'records':len(rows),'eligible_records':sum(map(eligible_evidence,rows)),
        'passages':state['passages'],'prefix':'none','training_performed':False,
        'embedding_seconds':state['embedding_seconds'],'build_num_gpu':num_gpu,
        'files':{name:hash_file(stage/name) for name in ('passages.jsonl','vectors.npy')}}
    (stage/'index_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    stage.rename(output)
    print(json.dumps(manifest,indent=2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--batch-size',type=int,default=16)
    p.add_argument('--num-gpu',type=int,default=0,help='0 for CPU; 99 for offline GPU build with Qwen unloaded')
    args=p.parse_args()
    if not 1<=args.batch_size<=128:raise ValueError('Invalid batch size')
    build(args.output,args.batch_size,args.num_gpu)
