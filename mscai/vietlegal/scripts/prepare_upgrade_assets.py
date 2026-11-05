"""Prepare pinned tokenizer assets; model weights remain outside source control."""
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from huggingface_hub import hf_hub_download

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]/'models/qwen_tokenizer';root.mkdir(parents=True,exist_ok=True)
    revision='a09a35458c702b33eeacc393d103063234e8bc28'
    path=hf_hub_download('Qwen/Qwen2.5-7B-Instruct','tokenizer.json',revision=revision)
    data=Path(path).read_bytes();expected='c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539'
    if hashlib.sha256(data).hexdigest()!=expected:raise ValueError('Official tokenizer hash mismatch')
    (root/'tokenizer.json').write_bytes(data)
    (root/'artifact_manifest.json').write_text(json.dumps({'repo':'Qwen/Qwen2.5-7B-Instruct','revision':revision,'sha256':expected}),encoding='utf-8')
    print('Qwen tokenizer pinned and prepared')
    from urllib.request import urlopen
    bge=Path(__file__).resolve().parents[1]/'models/bge_m3';bge.mkdir(parents=True,exist_ok=True)
    template=Path(__file__).resolve().parents[1]/'deploy-assets/bge-artifact.json'
    manifest=json.loads(template.read_text(encoding='utf-8'))
    tokenizer=bge/'tokenizer.json'
    if not tokenizer.exists():
        url='https://huggingface.co/BAAI/bge-m3/resolve/'+manifest['tokenizer_revision']+'/tokenizer.json'
        tokenizer.write_bytes(urlopen(url,timeout=180).read())
    if hashlib.sha256(tokenizer.read_bytes()).hexdigest()!=manifest['files'][0]['sha256']:
        raise ValueError('BGE tokenizer hash mismatch')
    (bge/'artifact_manifest.json').write_bytes(template.read_bytes())
    print('BGE tokenizer and original embedding artifact prepared')
