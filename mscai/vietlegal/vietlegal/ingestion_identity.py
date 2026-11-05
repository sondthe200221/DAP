"""Conservative text identity and an immutable indexing recipe, independent of filenames."""
import hashlib
import json
from pathlib import Path
import unicodedata
from psycopg.types.json import Jsonb
from qdrant_client import models
from .bge import verified_bge
from .database import connect

def normalize_text(text):
    # Keep whitespace, amounts, punctuation and clause boundaries intact.
    return unicodedata.normalize('NFC',text).replace('\r\n','\n').replace('\r','\n')

def content_hash(text):return hashlib.sha256(normalize_text(text).encode('utf-8')).hexdigest()

def recipe(config):
    from importlib.metadata import version
    for package,expected in {'pypdf':'6.20.1','python-docx':'1.2.0','tokenizers':'0.23.3'}.items():
        if version(package)!=expected:raise ValueError('Parser/tokenizer dependencies differ from indexing recipe v1')
    root=Path(config['retrieval']['cpu_dense']['model_path']);artifact=verified_bge(root)
    value={'embedding_model':artifact['model_id'],'embedding_revision':artifact['revision'],'dimension':1024,
           'artifact_sha256':hashlib.sha256((root/'artifact_manifest.json').read_bytes()).hexdigest(),
           'tokenizer_sha256':hashlib.sha256((root/'tokenizer.json').read_bytes()).hexdigest(),
           'normalization':'unicode-nfc-newlines-v1','parser':'native-pdf-docx-txt-v1-no-ocr',
           'chunker':'bge-token-spans-256-overlap-32-v1','distance':'Cosine'}
    fingerprint=hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return fingerprint,value

def ensure_profile(q,collection,config):
    fingerprint,value=recipe(config)
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",('index-profile:'+collection,))
        row=db.execute('SELECT fingerprint FROM vl_index_profiles WHERE collection_name=%s',(collection,)).fetchone()
        if row and row['fingerprint']!=fingerprint:raise ValueError('Index recipe changed; create a separate collection and validate before switching')
        if q.collection_exists(collection):
            vector=q.get_collection(collection).config.params.vectors
            if vector.size!=1024 or vector.distance!=models.Distance.COSINE:raise ValueError('Upload collection vector space mismatch')
            # Qdrant Cloud strict mode requires indexes on every field used by a filter.
            schema=q.get_collection(collection).payload_schema
            for field in ('upload_id','embedding_revision','index_fingerprint'):
                if field not in schema:q.create_payload_index(collection,field,models.PayloadSchemaType.KEYWORD,wait=True)
            if not row:
                unknown=q.count(collection,exact=True,count_filter=models.Filter(must_not=[
                    models.FieldCondition(key='embedding_revision',match=models.MatchValue(value=value['embedding_revision']))])).count
                if unknown:raise ValueError('Cannot certify an existing upload index with unknown model provenance')
        else:
            q.create_collection(collection,vectors_config=models.VectorParams(size=1024,distance=models.Distance.COSINE,on_disk=True))
            for field in ('upload_id','embedding_revision','index_fingerprint'):
                q.create_payload_index(collection,field,models.PayloadSchemaType.KEYWORD,wait=True)
        if not row:db.execute('INSERT INTO vl_index_profiles(collection_name,fingerprint,recipe) VALUES (%s,%s,%s)',(collection,fingerprint,Jsonb(value)))
    return fingerprint
