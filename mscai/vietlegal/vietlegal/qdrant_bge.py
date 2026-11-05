"""BGE passage search in Qdrant, grouped by source record before top-k."""
import os
from pathlib import Path
import numpy as np
from qdrant_client import QdrantClient, models
from .bge import verified_bge, BgeEncoder
from .cpu_dense import snapshot_hash, hash_file
from .retrieval import matches
from .database import connect

def client(config):
    url=os.environ.get('VIETLEGAL_QDRANT_URL',config.get('url','http://127.0.0.1:6335'))
    from .model_gateway import allowed_service_url
    allowed_service_url(url,'qdrant')
    return QdrantClient(url=url,api_key=os.environ.get('VIETLEGAL_QDRANT_API_KEY'),timeout=120)


def compact_record_filter(records,eligible_ids):
    """Use the smaller of inclusion/exclusion without changing the admissible set.

    The common no-user-filter query excludes only a few blocked sources instead
    of sending ~70k IDs to Qdrant Cloud on every question.
    """
    allowed=set(eligible_ids)
    excluded=[r['id'] for r in records if r['id'] not in allowed]
    if not excluded:return None
    if len(excluded)<len(allowed):
        return models.Filter(must_not=[models.FieldCondition(key='record_id',match=models.MatchAny(any=excluded))])
    return models.Filter(must=[models.FieldCondition(key='record_id',match=models.MatchAny(any=list(eligible_ids)))])

class QdrantBgeRetriever:
    dimension=1024
    def __init__(self,records,config):
        self.records=records;self.config=config;self.collection=config['collection']
        artifact=verified_bge(config['model_path'])
        with connect() as db:
            row=db.execute('SELECT manifest FROM vl_releases WHERE id=%s AND state=%s',
                           (config['release_id'],'active')).fetchone()
        if not row:raise ValueError('Qdrant release not activated')
        self.manifest=row['manifest']
        if (self.manifest['snapshot_sha256']!=snapshot_hash(records)
            or self.manifest['dimension']!=1024 or self.manifest['revision']!=artifact['revision']
            or self.manifest['model_artifact_sha256']!=hash_file(Path(config['model_path'])/'artifact_manifest.json')
            or self.manifest['model_id']!=artifact['model_id']):
            raise ValueError('Qdrant BGE release/model mismatch')
        self.client=client(config)
        info=self.client.get_collection(self.collection)
        vector=info.config.params.vectors
        if (vector.size!=1024 or vector.distance!=models.Distance.COSINE
            or self.client.count(self.collection,exact=True).count!=self.manifest['passages']):
            raise ValueError('Qdrant collection count/dimension mismatch')
        self.passages=range(self.manifest['passages'])
        self.by={r['id']:r for r in records}
        self.model=BgeEncoder(artifact,config.get('base_url','http://127.0.0.1:11434'),num_gpu=0)

    def search(self,question,top_k=5,filters=None):
        vector=np.asarray(next(self.model.query_embed(question)),dtype=np.float32)
        return self.search_vector(vector,top_k,filters)

    def search_vector(self,vector,top_k=5,filters=None):
        if not 1<=top_k<=100:raise ValueError('top_k must be between 1 and 100')
        vector=np.asarray(vector,dtype=np.float32)
        if vector.shape!=(1024,) or not np.isfinite(vector).all() or not np.linalg.norm(vector):return []
        ids=[r['id'] for r in self.records if matches(r,filters) and
             (r.get('doc_type')!='precedent' or r.get('metadata',{}).get('precedent_verification')=='verified')]
        if not ids:return []
        query_filter=compact_record_filter(self.records,ids)
        limit=min(len(ids),top_k+1)
        while True:
            groups=self.client.query_points_groups(self.collection,query=vector.tolist(),group_by='record_id',
                group_size=1,limit=limit,query_filter=query_filter,
                search_params=models.SearchParams(exact=self.config.get('exact',True)),with_payload=True).groups
            groups.sort(key=lambda g:(-g.hits[0].score,str(g.id)))
            if len(groups)<=top_k or limit>=len(ids) or groups[top_k-1].hits[0].score!=groups[-1].hits[0].score:break
            limit=min(len(ids),limit*2)
        result=[]
        for g in groups[:top_k]:
            hit=g.hits[0];payload=hit.payload;row=self.by.get(payload['record_id'])
            if not row or not matches(row,filters):raise ValueError('Qdrant source mapping mismatch')
            start,end=payload['start'],payload['end']
            if not 0<=start<end<=len(row['content']):raise ValueError('Qdrant source offset mismatch')
            result.append({**row,'score':float(hit.score),'retrieval_source':'cpu_dense',
                'retrieval_embedding':{'model_id':self.manifest['model_id'],'revision':self.manifest['revision'],'dimension':1024},
                'semantic_passage':{'start':start,'end':end,'index':payload['passage_index']}})
        return result
