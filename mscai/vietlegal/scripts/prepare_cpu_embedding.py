"""Fetch a pinned, non-executable multilingual CPU embedding artifact for measurement."""
from hashlib import sha256
import json
from pathlib import Path
import ssl
from time import perf_counter
import httpx

ROOT=Path(__file__).resolve().parents[1]
MODEL='minishlab/potion-multilingual-128M'
REVISION='73908c3438cf03b6a01bcb9611d62b23d0726f08'
EXPECTED={'model.safetensors':'14b5eb39cb4ce5666da8ad1f3dc6be4346e9b2d601c073302fa0a31bf7943397',
          'tokenizer.json':'19f1909063da3cfe3bd83a782381f040dccea475f4816de11116444a73e1b6a1',
          'config.json':'595e4cab2093732efd5dbe084fd5c1826b5eea693b73b4c1fd971672867d2e54'}

def digest(path):
 h=sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()

if __name__=='__main__':
 root=ROOT/'models/cpu_potion';root.mkdir(parents=True,exist_ok=True)
 with httpx.Client(verify=ssl.create_default_context(),trust_env=False,timeout=120,follow_redirects=True) as client:
  info=client.get('https://huggingface.co/api/models/'+MODEL+'/revision/'+REVISION,params={'blobs':'true'});info.raise_for_status();meta=info.json()
  revision=meta['sha'];siblings={row['rfilename']:row for row in meta['siblings']};files=[]
  if revision!=REVISION:raise ValueError('Unexpected upstream model revision')
  for name in ('model.safetensors','tokenizer.json','config.json'):
   if name not in siblings:continue
   target=root/name;expected=EXPECTED[name]
   if not target.exists() or expected and digest(target)!=expected:
    print('Downloading',name,'revision',revision,flush=True)
    temporary=target.with_suffix(target.suffix+'.part')
    with client.stream('GET',f'https://huggingface.co/{MODEL}/resolve/{revision}/{name}',params={'download':'true'}) as response:
     response.raise_for_status()
     with temporary.open('wb') as stream:
      for block in response.iter_bytes(1024*1024):stream.write(block)
    if expected and digest(temporary)!=expected:raise ValueError('Source model checksum mismatch')
    temporary.replace(target)
   files.append({'name':name,'sha256':digest(target),'bytes':target.stat().st_size})
  manifest={'model_id':MODEL,'revision':revision,'license':'MIT','dimension':256,'prefix':'none',
   'max_tokens':512,'pooling':'mean token vectors + L2; fastembed StaticTextEmbedding','files':files,'network_runtime':False}
  (root/'artifact_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 print(json.dumps(manifest,indent=2),flush=True)
 from fastembed import TextEmbedding
 start=perf_counter();model=TextEmbedding(model_name=MODEL,specific_model_path=str(root),local_files_only=True,mmap=True)
 print('load seconds',perf_counter()-start,flush=True)
 texts=['Công ty phải trả lãi do chậm thanh toán tiền hàng.','Quy định về tiền lương thử việc của người lao động.']*64
 start=perf_counter();vectors=list(model.embed(texts,batch_size=64));elapsed=perf_counter()-start
 print('128 texts seconds',elapsed,'dimension',len(vectors[0]),flush=True)
 (ROOT/'reports/cpu_embedding_feasibility.json').write_text(json.dumps({'artifact':manifest,'device':'CPU static numpy',
  'texts':len(texts),'seconds':elapsed,'dimension':len(vectors[0]),'training_performed':False},indent=2),encoding='utf-8')
