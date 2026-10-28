"""Build a separate, token-aware CPU dense index without overwriting another index."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from time import perf_counter
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_snapshot
from vietlegal.pipeline import eligible_evidence
from vietlegal.cpu_dense import CpuDenseRetriever,verified_model,load_model,hash_file,snapshot_hash,passage_spans,source_header
ROOT=Path(__file__).resolve().parents[1]


def build(output,extend_from=None):
 output=output.resolve()
 if output.exists():raise FileExistsError('Choose a new output directory; existing index preserved')
 if not output.is_relative_to(ROOT/'data'):raise ValueError('Index output must stay within profile data')
 records,config,_=load_snapshot();model_path=Path(config['retrieval']['cpu_dense']['model_path'])
 artifact=verified_model(model_path);parent=None;first_record=0
 if extend_from:
  parent_manifest=json.loads((extend_from/'index_manifest.json').read_text(encoding='utf-8'))
  first_record=parent_manifest['records']
  if first_record>len(records):raise ValueError('Parent corpus is longer than new snapshot')
  parent=CpuDenseRetriever(records[:first_record],{'index_path':str(extend_from),'model_path':str(model_path)})
  expected={'header_tokens':96,'body_tokens':256,'overlap_tokens':32,'source_offsets':'original characters','max_model_tokens':512}
  if parent_manifest['input_view']!=expected:raise ValueError('Parent input view differs')
 model=parent.model if parent else load_model(model_path)
 from tokenizers import Tokenizer
 tokenizer=Tokenizer.from_file(str(model_path/'tokenizer.json'));tokenizer.no_truncation();tokenizer.no_padding()
 output.parent.mkdir(parents=True,exist_ok=True);started=perf_counter();headers={}
 count=len(parent.passages) if parent else 0;existing_count=count
 eligible=sum(eligible_evidence(row) for row in records[:first_record]) if parent else 0
 with tempfile.TemporaryDirectory(prefix='.cpu-dense-build-',dir=output.parent) as temporary:
  stage=Path(temporary)
  if not stage.resolve().is_relative_to(output.parent):raise ValueError('Invalid staging path')
  with (stage/'passages.jsonl').open('w',encoding='utf-8',newline='\n') as stream:
   if parent:
    for p in parent.passages:stream.write(json.dumps(p)+'\n')
   for index,row in enumerate(records[first_record:],first_record):
    if not eligible_evidence(row):continue
    eligible+=1;headers[index]=source_header(row,tokenizer)
    for start,end in passage_spans(row['content'],tokenizer):
     p={'record_index':index,'record_id':row['id'],'start':start,'end':end}
     stream.write(json.dumps(p)+'\n');count+=1
    if index%5000==0:print('Chunked records',index,'passages',count,flush=True)
  vectors=np.lib.format.open_memmap(stage/'vectors.npy',mode='w+',dtype=np.float32,shape=(count,256))
  if parent:vectors[:existing_count]=parent.vectors
  batch=[];written=existing_count
  def save():
   nonlocal written
   values=np.asarray(list(model.embed(batch,batch_size=64)),dtype=np.float32)
   if values.shape!=(len(batch),256) or not np.isfinite(values).all():raise ValueError('Invalid CPU embeddings')
   vectors[written:written+len(batch)]=values;written+=len(batch);batch.clear()
  with (stage/'passages.jsonl').open(encoding='utf-8') as stream:
   for line in stream:
    p=json.loads(line)
    if p['record_index']<first_record:continue
    row=records[p['record_index']]
    batch.append(headers[p['record_index']]+'\n'+row['content'][p['start']:p['end']])
    if len(batch)>=64:save()
    if written and written%10000==0 and not batch:print('Embedded passages',written,'/',count,flush=True)
  if batch:save()
  vectors.flush();del vectors
  manifest={'schema_version':1,'snapshot_sha256':snapshot_hash(records),'model_id':artifact['model_id'],
    'revision':artifact['revision'],'dimension':256,'model_artifact_sha256':hash_file(model_path/'artifact_manifest.json'),
    'records':len(records),'eligible_records':eligible,'passages':count,'prefix':'none',
    'input_view':{'header_tokens':96,'body_tokens':256,'overlap_tokens':32,'source_offsets':'original characters','max_model_tokens':512},
    'files':{name:hash_file(stage/name) for name in ('passages.jsonl','vectors.npy')},
    'seconds':perf_counter()-started,'training_performed':False,'builder_sha256':hash_file(Path(__file__)),
    'implementation_sha256':hash_file(ROOT/'vietlegal/cpu_dense.py')}
  manifest['inactive_prefix_passages']=sum(not eligible_evidence(records[p['record_index']]) for p in parent.passages) if parent else 0
  if parent:manifest['parent_index']={'manifest_sha256':hash_file(extend_from/'index_manifest.json'),
     'snapshot_sha256':parent.manifest['snapshot_sha256'],'reused_passages':existing_count,
     'verified_prefix_records':first_record,'new_passages':count-existing_count}
  (stage/'index_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
  stage.rename(output)
 (ROOT/f'reports/{output.name}_build.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 print(json.dumps(manifest,indent=2),flush=True)

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=ROOT/'data/cpu-dense-v1')
 parser.add_argument('--extend-from',type=Path)
 args=parser.parse_args();build(args.output,args.extend_from)
