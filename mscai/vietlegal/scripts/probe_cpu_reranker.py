"""Download an INT8 multilingual reranker and measure CPU feasibility, not train it."""
from hashlib import sha256
import json
from pathlib import Path
import ssl
import sys
from time import perf_counter
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.cpu_dense import hash_file
ROOT=Path(__file__).resolve().parents[1]
REPO='onnx-community/bge-reranker-v2-m3-ONNX'
REVISION='6f5ff65298512715a1e669753bc754d2bc8f367b'
if __name__=='__main__':
 root=ROOT/'models/cpu_reranker';root.mkdir(parents=True,exist_ok=True);files=[]
 with httpx.Client(verify=ssl.create_default_context(),trust_env=False,timeout=120,follow_redirects=True) as client:
  response=client.get('https://huggingface.co/api/models/'+REPO+'/revision/'+REVISION,params={'blobs':'true'});response.raise_for_status();meta=response.json();revision=meta['sha']
  if revision!=REVISION:raise ValueError('Unexpected BGE trial revision')
  siblings={r['rfilename']:r for r in meta['siblings']}
  for name in ('onnx/model_int8.onnx','config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json'):
   if name not in siblings:continue
   path=root/name;path.parent.mkdir(parents=True,exist_ok=True);expected=siblings[name].get('lfs',{}).get('sha256')
   if not path.exists() or expected and hash_file(path)!=expected:
    print('Downloading reranker',name,revision,flush=True)
    temporary=path.with_suffix(path.suffix+'.part')
    with client.stream('GET',f'https://huggingface.co/{REPO}/resolve/{revision}/{name}',params={'download':'true'}) as data:
     data.raise_for_status()
     with temporary.open('wb') as stream:
      for block in data.iter_bytes(1024*1024):stream.write(block)
    if expected and hash_file(temporary)!=expected:raise ValueError('Reranker checksum mismatch')
    temporary.replace(path)
   files.append({'name':name,'sha256':hash_file(path),'bytes':path.stat().st_size})
 artifact={'model_id':'BAAI/bge-reranker-v2-m3-int8','repository':REPO,'revision':revision,'files':files,'license':'Apache-2.0','network_runtime':False}
 (root/'artifact_manifest.json').write_text(json.dumps(artifact,indent=2),encoding='utf-8')
 wanted={'Điều 20.2.LQ.26','Điều 34.11.LQ.301','Điều 12.1.LQ.115'};texts=[]
 for line in (ROOT/'data/processed/records.jsonl').open(encoding='utf-8'):
  row=json.loads(line)
  if row['article'] in wanted:texts.append((row['article_title']+'\n'+row['content'])[:1400])
 from fastembed.rerank.cross_encoder import TextCrossEncoder
 start=perf_counter();model=TextCrossEncoder(model_name=artifact['model_id'],specific_model_path=str(root),local_files_only=True,providers=['CPUExecutionProvider'],threads=4)
 load=perf_counter()-start
 model.model.tokenizer.enable_truncation(max_length=256)
 passages=(texts*6)[:16];start=perf_counter();scores=list(model.rerank('Công ty phải trả lương thử việc ít nhất bao nhiêu?',passages,batch_size=4));elapsed=perf_counter()-start
 result={'artifact':artifact,'device':'CPUExecutionProvider','threads':4,'context_limit':256,'pairs':len(passages),
   'load_seconds':load,'seconds':elapsed,'scores':scores,'training_performed':False}
 (ROOT/'reports/cpu_reranker_feasibility_repeat.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in result.items() if k!='artifact'},ensure_ascii=False),flush=True)
