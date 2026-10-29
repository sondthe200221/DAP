"""Record the installed Ollama BGE digest and fetch a pinned official tokenizer."""
import json
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.cpu_dense import hash_file

ROOT=Path(__file__).resolve().parents[1]
REVISION='5617a9f61b028005a4858fdac845db406aefb181'

if __name__=='__main__':
    root=ROOT/'models/bge_m3'; root.mkdir(parents=True,exist_ok=True)
    with httpx.Client(trust_env=False,follow_redirects=True,timeout=180) as c:
        r=c.get('http://127.0.0.1:11434/api/tags');r.raise_for_status()
        model=next(m for m in r.json()['models'] if m['name']=='bge-m3:567m')
        path=root/'tokenizer.json'
        if not path.exists():
            r=c.get(f'https://huggingface.co/BAAI/bge-m3/resolve/{REVISION}/tokenizer.json');r.raise_for_status()
            path.write_bytes(r.content)
    artifact={'model_id':'BAAI/bge-m3','ollama_model':model['name'],
        'revision':model['digest'],'revision_kind':'ollama_content_sha256',
        'tokenizer_revision':REVISION,'dimension':1024,'prefix':'none',
        'pooling':'Ollama BGE-M3 dense embedding; L2 normalized',
        'files':[{'name':'tokenizer.json','sha256':hash_file(path)}]}
    (root/'artifact_manifest.json').write_text(json.dumps(artifact,indent=2),encoding='utf-8')
    print(json.dumps(artifact,indent=2))
