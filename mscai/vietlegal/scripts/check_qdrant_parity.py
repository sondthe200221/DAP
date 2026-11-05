"""Compare the same BGE query vectors against preserved NumPy and Qdrant."""
import json
import argparse
import os
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.settings import load_environment
from vietlegal.retrieval import matches

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--cloud',action='store_true');args=parser.parse_args()
    root=Path(__file__).resolve().parents[1];load_environment();os.environ['VIETLEGAL_CONFIG']=str(root/'config.upgrade.yaml')
    from vietlegal.api import load_snapshot
    from vietlegal.qdrant_bge import QdrantBgeRetriever
    records,cfg,_=load_snapshot()
    if args.cloud:
        cloud=json.loads((root/'data/runtime/cloud-private/cloud-config.json').read_text(encoding='utf-8'))
        # Record bodies stay local for this diagnostic; complete Supabase parity is checked separately.
        for key in ('VIETLEGAL_QDRANT_URL','VIETLEGAL_QDRANT_API_KEY','VIETLEGAL_SERVICE_HOSTS'):
            os.environ[key]=cloud[key]
    q=QdrantBgeRetriever(records,cfg['retrieval']['cpu_dense'])
    vectors=np.load(root/'data/bge-m3-full-20261029/vectors.npy',mmap_mode='r')
    passages=[json.loads(x) for x in (root/'data/bge-m3-full-20261029/passages.jsonl').read_text().splitlines()]
    indices=np.array([p['record_index'] for p in passages]);checks=[]
    cases=[('Cổ đông phổ thông có quyền gì?',None),('Co dong pho thong co quyen gi?',None),
           ('Người lao động làm thêm giờ được trả lương thế nào?',{'topic_number':20}),
           ('Quyền cổ đông',{'topic_number':12}),('Căn cứ nào?',{'law_id':'does-not-exist'})]
    for question,filters in cases:
        vector=np.array(next(q.model.query_embed(question)),dtype=np.float32);scores=vectors@vector
        doc_scores=np.full(len(records),-np.inf,dtype=np.float32);np.maximum.at(doc_scores,indices,scores)
        eligible=[i for i,r in enumerate(records) if matches(r,filters) and np.isfinite(doc_scores[i])]
        eligible.sort(key=lambda i:(-doc_scores[i],records[i]['id']));expected=[records[i]['id'] for i in eligible[:5]]
        actual=q.search_vector(vector,5,filters);ids=[r['id'] for r in actual]
        check={'question':question,'filters':filters,'expected':expected,'actual':ids,'passed':ids==expected,
               'max_score_difference':max([abs(float(doc_scores[eligible[i]])-r['score']) for i,r in enumerate(actual)] or [0])}
        checks.append(check);print(json.dumps(check,ensure_ascii=True),flush=True)
    q.client.close();out=root/'reports/upgrade'/('cloud-qdrant-parity.json' if args.cloud else 'qdrant-parity.json');out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps({'checks':checks,'passed':all(c['passed'] for c in checks),
        'cloud_qdrant_queries':args.cloud,'query_encoder':'local pinned Ollama BGE; HF worker not tested by this diagnostic'},ensure_ascii=False,indent=2),encoding='utf-8')
    if not all(c['passed'] for c in checks):raise SystemExit(1)
