"""Fetch the upstream multilingual MiniLM reranker's pinned AVX2 INT8 export."""
from hashlib import sha256
import json
from pathlib import Path
import ssl
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.cpu_dense import hash_file
ROOT=Path(__file__).resolve().parents[1]
REPO='cross-encoder/mmarco-mMiniLMv2-L12-H384-v1'
REVISION='1427fd652930e4ba29e8149678df786c240d8825'
MODEL_FILE='onnx/model_quint8_avx2.onnx'
EXPECTED={'onnx/model_quint8_avx2.onnx': '6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b', 'config.json': 'cc2cfe51aa3fd759d21d21acf5dfd6994aa67a3c9210636d22e143699d336c77', 'tokenizer.json': '62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626', 'tokenizer_config.json': 'e7fbfbfa6347b4e414c1cee50d142e2c2f9a895dad68b068ae83a8b564c3837e', 'special_tokens_map.json': '378eb3bf733eb16e65792d7e3fda5b8a4631387ca04d2015199c4d4f22ae554d'}
if __name__=='__main__':
 root=ROOT/'models/cpu_minilm_reranker';root.mkdir(parents=True,exist_ok=True);files=[]
 with httpx.Client(verify=ssl.create_default_context(),trust_env=False,timeout=120,follow_redirects=True) as client:
  r=client.get(f'https://huggingface.co/api/models/{REPO}/revision/{REVISION}',params={'blobs':'true'});r.raise_for_status();meta=r.json()
  if meta['sha']!=REVISION:raise ValueError('Unexpected model revision')
  siblings={row['rfilename']:row for row in meta['siblings']}
  for name in (MODEL_FILE,'config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json'):
   row=siblings[name];path=root/name;path.parent.mkdir(parents=True,exist_ok=True);expected=EXPECTED[name]
   if not path.exists() or expected and hash_file(path)!=expected:
    print('Downloading MiniLM',name,flush=True);temporary=path.with_suffix(path.suffix+'.part')
    with client.stream('GET',f'https://huggingface.co/{REPO}/resolve/{REVISION}/{name}',params={'download':'true'}) as response:
     response.raise_for_status()
     with temporary.open('wb') as stream:
      for block in response.iter_bytes(1024*1024):stream.write(block)
    if expected and hash_file(temporary)!=expected:raise ValueError('MiniLM model checksum mismatch')
    temporary.replace(path)
   files.append({'name':name,'sha256':hash_file(path),'bytes':path.stat().st_size})
 artifact={'model_id':REPO,'revision':REVISION,'model_file':MODEL_FILE,'files':files,'license':'Apache-2.0','network_runtime':False}
 (root/'artifact_manifest.json').write_bytes(json.dumps(artifact,indent=2).encode())
 (ROOT/'reports/cpu_minilm_artifact.json').write_text(json.dumps(artifact,indent=2),encoding='utf-8')
 print('Pinned artifact SHA256',hash_file(root/'artifact_manifest.json'),flush=True)
