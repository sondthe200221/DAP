"""Structural/self-vector smoke test; NOT a query-embedding compatibility test."""
import json
from pathlib import Path
import uuid
import pyarrow.parquet as pq
from qdrant_client import QdrantClient, models

if __name__=='__main__':
    data=Path('data/processed'); root=Path('data/qdrant-v2')
    manifest=json.loads((root/'index_manifest.json').read_text())
    client=QdrantClient(path=str(root)); count=client.count('vietlegal',exact=True).count
    assert count==manifest['count']
    results=[]
    for source in ['anle','phapdien']:
        row=next(pq.ParquetFile(data/f'{source}_filtered.parquet').iter_batches(batch_size=1)).to_pylist()[0]
        point=client.retrieve('vietlegal',[str(uuid.UUID(row['id']))],with_vectors=True)[0]
        assert point.payload['record_id']==row['id']
        hits=client.query_points('vietlegal',query=row['embedding'],limit=10,
            query_filter=models.Filter(must=[models.FieldCondition(key='source',match=models.MatchValue(value=source))])).points
        assert any(h.payload['record_id']==row['id'] for h in hits)
        assert all(h.payload['source']==source for h in hits)
        results.append({'source':source,'record_id':row['id'],'self_in_top10':True,'top_score':hits[0].score})
    client.close()
    report={'count':count,'passed':True,'checks':results,'query_embedding_compatibility_verified':False}
    Path('reports/qdrant_smoke.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
