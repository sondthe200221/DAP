"""Measure positive/negative cosine against original vectors on CPU."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
import pyarrow.parquet as pq

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,default=Path('data/processed'))
    p.add_argument('--model',type=Path,required=True)
    p.add_argument('--revision',required=True,help='Verified original checkpoint commit; never guess')
    p.add_argument('--pairs',type=Path,required=True,help='JSONL: question,positive_id,negative_id,reviewed')
    p.add_argument('--output',type=Path,default=Path('reports/embedding_compat_check.json'))
    args=p.parse_args()
    pairs=[json.loads(s) for s in args.pairs.read_text(encoding='utf-8').splitlines() if s.strip()]
    if len(pairs)<5 or any(not x.get('reviewed') for x in pairs): raise ValueError('Need >=5 reviewed pairs')
    manifest=json.loads((args.data/'corpus_manifest.json').read_text())
    if manifest.get('revision')!=args.revision:
        raise ValueError('First record verified original revision in corpus_manifest.json; dataset does not supply it')
    from sentence_transformers import SentenceTransformer
    model=SentenceTransformer(str(args.model),device='cpu',local_files_only=True,trust_remote_code=False,
                              model_kwargs={'attn_implementation':'sdpa'})
    desired={x[k] for x in pairs for k in ['positive_id','negative_id']}; vectors={}
    for path in args.data.glob('*_filtered.parquet'):
        for batch in pq.ParquetFile(path).iter_batches(batch_size=64,columns=['id','embedding']):
            for row in batch.to_pylist():
                if row['id'] in desired: vectors[row['id']]=np.array(row['embedding'])
    prefix='query: '; measured=[]
    for pair in pairs:
        start=time.perf_counter()
        query=model.encode(pair['question'],prompt=prefix,normalize_embeddings=True)
        if len(query)!=4096: raise ValueError('Wrong dimension')
        scores={kind:float(np.dot(query,vectors[pair[kind+'_id']])/np.linalg.norm(vectors[pair[kind+'_id']])) for kind in ['positive','negative']}
        measured.append({**pair,**scores,'cpu_ms':1000*(time.perf_counter()-start)})
    positive=float(np.mean([r['positive'] for r in measured])); negative=float(np.mean([r['negative'] for r in measured]))
    report={**{k:manifest[k] for k in ['model_id','revision','dimension','records_sha256']},
            'query_prefix':prefix,'passed':all(r['positive']>r['negative'] for r in measured),
            'pairs_tested':len(measured),'mean_positive_cosine':positive,'mean_negative_cosine':negative,'measurements':measured}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Passed: {report["passed"]}. Set corpus query_prefix to the measured prefix after review.')
