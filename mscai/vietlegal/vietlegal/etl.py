"""Lossless, provenance-aware import of the two supplied ViLA corpora."""
from collections import defaultdict
from array import array
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import unicodedata

MODEL_ID = 'nvidia/Nemotron-3-Embed-8B-BF16'


def clean(value):
    return unicodedata.normalize('NFC', str(value or '')).strip()


def key(source, row):
    return (row.get('subject_id'), row.get('article_id')) if source == 'phapdien' else (row.get('doc_name'),)


def select_document(source, row):
    if source == 'phapdien':
        return bool(clean(row.get('content_text')))
    return bool(clean(row.get('markdown')))


def canonical_record(source, row):
    content = clean(row.get('content_text') if source == 'phapdien' else row.get('markdown'))
    identity = json.dumps([source, key(source, row), content], ensure_ascii=False)
    record = dict(id=sha256(identity.encode()).hexdigest()[:32], content=content, source=source)
    if source == 'phapdien':
        note = clean(row.get('source_note_text'))
        instrument = re.search(r'\b\d{1,4}/\d{4}/[\wĐđ-]+', note)
        record.update(law_id=instrument.group() if instrument else clean(row.get('subject_id')),
                      law_name=note or clean(row.get('subject_title_vi') or row.get('subject_title')),
                      doc_type='law', article=clean(row.get('article_id')),
                      article_title=clean(row.get('article_title')), author='Bộ Tư pháp',
                      source_url=clean(row.get('source_url')), chapter=clean(row.get('chapter_title')))
    else:
        precedent = row.get('is_precedent') is True
        reference = clean(row.get('precedent_number') if precedent else row.get('official_document_id'))
        record.update(law_id=reference or clean(row.get('doc_name')),
                      law_name=('Án lệ ' if precedent else 'Bản án ') + reference,
                      doc_type='precedent' if precedent else 'judgment', article=reference,
                      article_title=('Án lệ ' if precedent else 'Bản án ') + reference,
                      author=clean(row.get('court')), source_url=clean(row.get('web_url')), chapter='')
    record['metadata'] = {k: v for k, v in row.items() if k not in {'content_text', 'markdown'}}
    return record


def valid_vector(row):
    values = row.get('embedding') or []
    return (row.get('embedding_dim') == 4096 and len(values) == 4096
            and all(math.isfinite(x) for x in values) and any(x != 0 for x in values)
            and row.get('embedding_model_id') == MODEL_ID)


def join_vectors(source, documents, embeddings):
    grouped = defaultdict(list)
    for row in embeddings:
        grouped[key(source, row)].append(row)
    accepted, rejected, seen = [], [], set()
    for doc in documents:
        if not select_document(source, doc):
            continue
        record = canonical_record(source, doc)
        if record['id'] in seen:
            continue
        seen.add(record['id'])
        candidates = grouped.get(key(source, doc), [])
        # Phapdien stores SHA-256(raw UTF-8 text) truncated to 32 hex digits.
        # Match before deduplicating: one article key can have several versions.
        hash_mismatch = False
        if source == 'phapdien' and any(r.get('embedding_text_hash') for r in candidates):
            digest = sha256(doc['content_text'].encode('utf-8')).hexdigest()[:32]
            candidates = [r for r in candidates if r.get('embedding_text_hash') == digest]
            hash_mismatch = not candidates
        # Equal duplicate rows are safe; conflicting vectors are not.
        unique = {json.dumps([r.get('embedding'), r.get('embedding_model_id'), r.get('embedding_dim')]): r for r in candidates}
        reason = None
        if not unique:
            reason = 'embedding_text_mismatch' if hash_mismatch else 'missing_embedding'
        elif len(unique) > 1:
            reason = 'ambiguous_embedding'
        else:
            emb = next(iter(unique.values()))
            if not valid_vector(emb):
                reason = 'invalid_embedding'
        if reason:
            rejected.append({'id': record['id'], 'key': key(source, doc), 'reason': reason})
            continue
        record.update(embedding=emb['embedding'], embedding_dim=4096,
                      embedding_model_id=emb['embedding_model_id'])
        record['metadata']['embedding_provenance'] = {k: v for k, v in emb.items() if k.startswith('embedding_')}
        accepted.append(record)
    return accepted, rejected


def run_etl(dataset_root: Path, output: Path):
    """Stream vectors to disk so importing the complete corpus fits a CPU laptop."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    output.mkdir(parents=True, exist_ok=True)
    reports, count = {}, 0
    fields = ['id','source','doc_type','law_id','law_name','article','article_title',
              'content','author','source_url','chapter','metadata']
    schema = pa.schema([(field,pa.string()) for field in fields] + [
        ('embedding',pa.list_(pa.float64())), ('embedding_dim',pa.int64()),
        ('embedding_model_id',pa.string()), ('_join_lane',pa.string())])
    with (output/'records.jsonl').open('w',encoding='utf-8') as stream:
        for source, folder in [('phapdien','phapdien-moj-gov-vn'),('anle','anle-toaan-gov-vn')]:
            root=dataset_root/folder
            docs_by_key=defaultdict(list); docs={}; profile={}; selected=0
            states={}; keys_with_hash=set(); keys_with_vectors=set(); buffer=[]
            scratch=output/f'.{source}-candidates.parquet'
            with pq.ParquetWriter(scratch,schema) as writer:
                for kind in ('documents','embeddings'):
                    total,nulls,schemas=0,defaultdict(int),{}
                    files=sorted(root.glob(f'{kind}-*.parquet'))
                    if not files: raise FileNotFoundError(f'No {kind} shards in {root}')
                    for path in files:
                        pf=pq.ParquetFile(path); schemas[path.name]=str(pf.schema_arrow)
                        for batch in pf.iter_batches(batch_size=128):
                            total+=batch.num_rows
                            for name,column in zip(batch.schema.names,batch.columns): nulls[name]+=column.null_count
                            if kind=='documents':
                                for doc in batch.to_pylist():
                                    if not select_document(source,doc): continue
                                    selected+=1; record=canonical_record(source,doc)
                                    if record['id'] in docs: continue
                                    raw_hash=sha256(doc['content_text'].encode('utf-8')).hexdigest()[:32] if source=='phapdien' else None
                                    docs[record['id']]=(record,raw_hash,key(source,doc))
                                    docs_by_key[key(source,doc)].append(record['id'])
                                continue
                            names=['subject_id','article_id'] if source=='phapdien' else ['doc_name']
                            columns=[batch.column(name).to_pylist() for name in names]
                            mask=pa.array([tuple(values) in docs_by_key for values in zip(*columns)])
                            for emb in batch.filter(mask).to_pylist():
                                join_key=key(source,emb); keys_with_vectors.add(join_key)
                                text_hash=emb.get('embedding_text_hash') if source=='phapdien' else None
                                lane='hash' if text_hash else 'plain'
                                if text_hash: keys_with_hash.add(join_key)
                                values=emb.get('embedding') or []
                                fingerprint=sha256(array('d',values).tobytes()+json.dumps([
                                    emb.get('embedding_model_id'),emb.get('embedding_dim')]).encode()).digest()
                                for record_id in docs_by_key[join_key]:
                                    record,raw_hash,_=docs[record_id]
                                    if text_hash and text_hash!=raw_hash: continue
                                    state_key=(record_id,lane)
                                    previous=states.get(state_key)
                                    if previous:
                                        if previous['fingerprint']!=fingerprint: previous['conflict']=True
                                        continue
                                    valid=valid_vector(emb)
                                    states[state_key]={'fingerprint':fingerprint,'conflict':False,'valid':valid}
                                    if not valid: continue
                                    metadata={**record['metadata'],'embedding_provenance':{
                                        k:v for k,v in emb.items() if k.startswith('embedding_')}}
                                    buffer.append({**record,'metadata':json.dumps(metadata,ensure_ascii=False),
                                        'embedding':values,'embedding_dim':4096,'embedding_model_id':emb['embedding_model_id'],
                                        '_join_lane':lane})
                                    if len(buffer)>=128:
                                        writer.write_table(pa.Table.from_pylist(buffer,schema=schema)); buffer.clear()
                        print(f'{source}: scanned {kind} shard {path.name}',flush=True)
                    profile[kind]={'rows':total,'nulls':dict(nulls),'schemas':schemas,'shards':len(files)}
                if buffer: writer.write_table(pa.Table.from_pylist(buffer,schema=schema)); buffer.clear()
            accepted={}; rejected=[]; numbers=[]
            for record_id,(record,_,join_key) in docs.items():
                lane='hash' if join_key in keys_with_hash else 'plain'
                state=states.get((record_id,lane))
                reason=None
                if not state: reason='embedding_text_mismatch' if join_key in keys_with_hash else 'missing_embedding'
                elif state['conflict']: reason='ambiguous_embedding'
                elif not state['valid']: reason='invalid_embedding'
                if reason: rejected.append({'id':record_id,'key':join_key,'reason':reason})
                else:
                    accepted[record_id]=lane
                    if record['doc_type']=='precedent': numbers.append(record['article'])
            final_schema=pa.schema([field for field in schema if field.name!='_join_lane'])
            with pq.ParquetWriter(output/f'{source}_filtered.parquet',final_schema) as final_writer:
                for batch in pq.ParquetFile(scratch).iter_batches(batch_size=128):
                    ids=batch.column('id').to_pylist(); lanes=batch.column('_join_lane').to_pylist()
                    filtered=batch.filter(pa.array([accepted.get(record_id)==lane for record_id,lane in zip(ids,lanes)]))
                    table=pa.Table.from_batches([filtered]).drop(['_join_lane'])
                    final_writer.write_table(table)
                    for row in table.drop(['embedding']).to_pylist():
                        row['metadata']=json.loads(row['metadata'])
                        stream.write(json.dumps(row,ensure_ascii=False)+'\n'); count+=1
            scratch.unlink()
            profile.update(selected_documents=selected,accepted=len(accepted),rejected=rejected,precedent_numbers=sorted(numbers))
            reports[source]=profile
            print(f'{source}: {selected} selected, {len(accepted)} accepted, {len(rejected)} rejected',flush=True)
    (output / 'profile.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')
    digest=sha256()
    with (output/'records.jsonl').open('rb') as records_file:
        for chunk in iter(lambda:records_file.read(1024*1024),b''): digest.update(chunk)
    manifest = dict(model_id=MODEL_ID, dimension=4096, revision=None, query_prefix=None,
                    passage_prefix='passage:', pooling='mean + L2 (dataset README)',
                    count=count, compatibility_verified=False,import_scope='all_source_documents',
                    records_sha256=digest.hexdigest())
    (output / 'corpus_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return reports
