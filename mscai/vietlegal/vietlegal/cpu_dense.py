"""Independent CPU passage embeddings; never reuse the legacy Nemotron vectors."""
from hashlib import sha256
import json
from pathlib import Path
import re
import numpy as np
from .retrieval import matches


def hash_file(path):
    digest=sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def snapshot_hash(records):
    digest=sha256()
    for row in records:
        metadata=row.get('metadata',{})
        value={key:row.get(key) for key in ('id','source','doc_type','law_id','law_name','article','article_title')}
        value['content_sha256']=sha256(row['content'].encode()).hexdigest()
        value['metadata']={key:metadata.get(key) for key in ('topic_number','category','is_precedent','precedent_verification','subject_title_vi')}
        digest.update(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()+b'\n')
    return digest.hexdigest()


def verified_model(path):
    path=Path(path)
    manifest=json.loads((path/'artifact_manifest.json').read_text(encoding='utf-8'))
    if (manifest.get('model_id')!='minishlab/potion-multilingual-128M'
            or manifest.get('dimension')!=256 or not re.fullmatch(r'[0-9a-f]{40}',manifest.get('revision',''))):
        raise ValueError('Unsupported or unpinned CPU embedding model')
    if not {'model.safetensors','tokenizer.json'}<={entry['name'] for entry in manifest['files']}:
        raise ValueError('CPU model manifest is incomplete')
    for entry in manifest['files']:
        file=path/entry['name']
        if not file.resolve().is_relative_to(path.resolve()) or hash_file(file)!=entry['sha256']:
            raise ValueError('CPU embedding artifact hash mismatch')
    return manifest


def load_model(path):
    from fastembed import TextEmbedding
    return TextEmbedding(model_name='minishlab/potion-multilingual-128M',
                         specific_model_path=str(path),local_files_only=True,mmap=True)


def passage_spans(content,tokenizer,max_tokens=256,overlap=32):
    """Return exact original character offsets; overlap is measured in tokens."""
    if not 0<=overlap<max_tokens:raise ValueError('Invalid passage overlap')
    offsets=tokenizer.encode(content,add_special_tokens=False).offsets
    for first in range(0,len(offsets),max_tokens-overlap):
        last=min(first+max_tokens,len(offsets))
        start,end=offsets[first][0],offsets[last-1][1]
        if end>start:yield start,end
        if last==len(offsets):break


def source_header(row,tokenizer):
    text=str(row.get('metadata',{}).get('subject_title_vi') or row.get('law_name',''))+'\n'+row.get('article_title','')
    offsets=tokenizer.encode(text,add_special_tokens=False).offsets
    return text[:offsets[min(96,len(offsets))-1][1]] if offsets else ''


class CpuDenseRetriever:
    dimension=256

    def _artifact(self,path):
        return verified_model(path)

    def _encoder(self,path):
        return load_model(path)

    def __init__(self,records,config):
        self.records=records; self.config=config
        root=Path(config['index_path']);model_path=Path(config['model_path'])
        self.manifest=json.loads((root/'index_manifest.json').read_text(encoding='utf-8'))
        artifact=self._artifact(model_path)
        if (self.manifest.get('dimension')!=self.dimension or self.manifest.get('model_id')!=artifact['model_id']
                or self.manifest['snapshot_sha256']!=snapshot_hash(records)
                or self.manifest['model_artifact_sha256']!=hash_file(model_path/'artifact_manifest.json')
                or self.manifest['revision']!=artifact['revision']):
            raise ValueError('CPU dense index is stale or uses another embedding space')
        for name in ('vectors.npy','passages.jsonl'):
            if hash_file(root/name)!=self.manifest['files'][name]:raise ValueError('CPU dense index hash mismatch')
        self.vectors=np.load(root/'vectors.npy',mmap_mode='r',allow_pickle=False)
        self.passages=[json.loads(line) for line in (root/'passages.jsonl').read_text(encoding='utf-8').splitlines()]
        if (self.vectors.shape!=(len(self.passages),self.dimension) or not np.isfinite(self.vectors).all()
                or self.manifest.get('passages')!=len(self.passages) or self.manifest.get('records')!=len(records)):
            raise ValueError('Invalid CPU passage vectors')
        norms=np.sqrt(np.einsum('ij,ij->i',self.vectors,self.vectors))
        self.valid_passages=norms>0
        if not np.all(np.abs(norms[self.valid_passages]-1)<1e-3):raise ValueError('CPU vectors must be L2 normalized')
        self.row_indices=np.asarray([p['record_index'] for p in self.passages],dtype=np.int64)
        if len(self.row_indices) and (self.row_indices.min()<0 or self.row_indices.max()>=len(records)):
            raise ValueError('Invalid CPU passage record mapping')
        for p in self.passages:
            row=records[p['record_index']]
            if row['id']!=p['record_id'] or not 0<=p['start']<p['end']<=len(row['content']):
                raise ValueError('Invalid CPU passage source offset')
            if row.get('doc_type')=='precedent' and row.get('metadata',{}).get('precedent_verification')!='verified':
                raise ValueError('Unverified precedent in CPU index')
        self.model=self._encoder(model_path)

    def search(self,question,top_k=5,filters=None):
        if not 1<=top_k<=100:raise ValueError('top_k must be between 1 and 100')
        vector=np.asarray(next(self.model.query_embed(question)),dtype=np.float32)
        if vector.shape!=(self.dimension,) or not np.isfinite(vector).all() or not np.linalg.norm(vector):return []
        scores=self.vectors@vector
        scores[~self.valid_passages]=-np.inf
        document_scores=np.full(len(self.records),-np.inf,dtype=np.float32)
        np.maximum.at(document_scores,self.row_indices,scores)
        eligible=[i for i,row in enumerate(self.records) if matches(row,filters) and np.isfinite(document_scores[i])]
        eligible.sort(key=lambda i:(-document_scores[i],self.records[i]['id']))
        results=[]
        for index in eligible[:top_k]:
            locations=np.flatnonzero(self.row_indices==index)
            best=locations[np.argmax(scores[locations])]
            passage=self.passages[int(best)]
            results.append({**self.records[index],'score':float(document_scores[index]),'retrieval_source':'cpu_dense',
                            'retrieval_embedding':{'model_id':self.manifest['model_id'],'revision':self.manifest['revision'],'dimension':self.dimension},
                            'semantic_passage':{'start':passage['start'],'end':passage['end'],'index':int(best)}})
        return results
