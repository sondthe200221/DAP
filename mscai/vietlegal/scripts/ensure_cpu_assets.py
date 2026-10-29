"""Prepare optional CPU retrieval assets during setup; runtime stays local-only."""
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_snapshot
from vietlegal.cpu_dense import CpuDenseRetriever,verified_model
from vietlegal.cpu_reranker import CpuCrossEncoder
from scripts.build_cpu_dense_index import build
from vietlegal.bge import BgeDenseRetriever,verified_bge
ROOT=Path(__file__).resolve().parents[1]

if __name__=='__main__':
    records,config,_=load_snapshot();retrieval=config['retrieval']
    if retrieval['mode'] in {'cpu_dense','cpu_hybrid'}:
        model=Path(retrieval['cpu_dense']['model_path'])
        index=Path(retrieval['cpu_dense']['index_path'])
        if retrieval['cpu_dense'].get('backend')=='bge_m3':
            if not (model/'artifact_manifest.json').exists():
                subprocess.run([sys.executable,str(ROOT/'scripts/prepare_bge.py')],cwd=ROOT,check=True)
            verified_bge(model)
            if not index.exists():
                subprocess.run([sys.executable,str(ROOT/'scripts/build_bge_index.py'),'--output',str(index)],cwd=ROOT,check=True)
            BgeDenseRetriever(records,retrieval['cpu_dense'])
        else:
            if not (model/'artifact_manifest.json').exists():
                subprocess.run([sys.executable,str(ROOT/'scripts/prepare_cpu_embedding.py')],cwd=ROOT,check=True)
            verified_model(model)
            if not index.exists():build(index)
            CpuDenseRetriever(records,retrieval['cpu_dense'])
        print('CPU dense index verified; existing data preserved.',flush=True)
    if retrieval.get('cpu_reranker',{}).get('enabled'):
        model=Path(retrieval['cpu_reranker']['model_path'])
        if not (model/'artifact_manifest.json').exists():
            subprocess.run([sys.executable,str(ROOT/'scripts/prepare_cpu_minilm.py')],cwd=ROOT,check=True)
        CpuCrossEncoder(retrieval['cpu_reranker'])
        print('CPU reranker verified; no model training.',flush=True)
