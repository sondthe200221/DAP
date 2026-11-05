"""Pinned BGE-M3 through local Ollama. CPU queries leave VRAM for Qwen."""
import json
import os
from pathlib import Path
import httpx
import numpy as np
from .cpu_dense import CpuDenseRetriever, hash_file
from .local_models import validate_local_url


def verified_bge(path):
    root=Path(path).resolve()
    artifact=json.loads((root/'artifact_manifest.json').read_text(encoding='utf-8'))
    if artifact.get('model_id')!='BAAI/bge-m3' or artifact.get('dimension')!=1024:
        raise ValueError('Unsupported BGE artifact')
    if len(artifact.get('revision',''))!=64:
        raise ValueError('BGE Ollama content digest missing')
    for entry in artifact['files']:
        file=(root/entry['name']).resolve()
        if not file.is_relative_to(root) or hash_file(file)!=entry['sha256']:
            raise ValueError('BGE tokenizer artifact hash mismatch')
    if not any(e['name']=='tokenizer.json' for e in artifact['files']):
        raise ValueError('BGE tokenizer missing')
    return artifact


class BgeEncoder:
    def __init__(self,artifact,base_url='http://127.0.0.1:11434',num_gpu=0):
        from .model_gateway import allowed_service_url
        base_url=os.environ.get('VIETLEGAL_EMBEDDING_URL',os.environ.get('VIETLEGAL_MODEL_URL',base_url))
        allowed_service_url(base_url)
        self.artifact=artifact; self.base_url=base_url.rstrip('/'); self.num_gpu=num_gpu

    def embed(self,texts,batch_size=16,num_ctx=512):
        texts=list(texts)
        with httpx.Client(trust_env=False,follow_redirects=False,timeout=180) as client:
            key=os.environ.get('VIETLEGAL_EMBEDDING_API_KEY',os.environ.get('VIETLEGAL_MODEL_API_KEY'))
            headers={'Authorization':'Bearer '+key} if key else {}
            response=client.get(self.base_url+'/api/tags',headers=headers); response.raise_for_status()
            models=response.json()['models']
            if not any(m['name']==self.artifact['ollama_model'] and m['digest']==self.artifact['revision'] for m in models):
                raise ValueError('BGE model digest differs from the index artifact')
            for first in range(0,len(texts),batch_size):
                batch=texts[first:first+batch_size]
                response=client.post(self.base_url+'/api/embed',headers=headers,json={
                    'model':self.artifact['ollama_model'],'input':batch,'truncate':False,
                    'keep_alive':'10m','options':{'num_gpu':self.num_gpu,'num_ctx':num_ctx,'num_batch':512}})
                response.raise_for_status()
                vectors=np.asarray(response.json()['embeddings'],dtype=np.float32)
                if vectors.shape!=(len(batch),1024) or not np.isfinite(vectors).all():
                    raise ValueError('Invalid BGE embedding dimensions or values')
                norms=np.linalg.norm(vectors,axis=1,keepdims=True)
                if np.any(norms==0):raise ValueError('Empty BGE embedding')
                yield from vectors/norms

    def query_embed(self,question):
        # API questions can exceed passage length; never truncate them silently.
        return self.embed([question],batch_size=1,num_ctx=8192)


class BgeDenseRetriever(CpuDenseRetriever):
    dimension=1024

    def __init__(self,records,config):
        super().__init__(records,config)
        if not self.valid_passages.all():
            raise ValueError('Incomplete BGE index: zero vectors')
        if any(records[p['record_index']].get('metadata',{}).get('retrieval_status')=='superseded_extraction'
               for p in self.passages):
            raise ValueError('Blocked extraction in BGE index')

    def _artifact(self,path):
        return verified_bge(path)

    def _encoder(self,path):
        return BgeEncoder(verified_bge(path),self.config.get('base_url','http://127.0.0.1:11434'),num_gpu=0)
