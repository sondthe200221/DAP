"""Lossless, provenance-aware import of the two supplied ViLA corpora."""
from collections import defaultdict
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
        # Actual supplied ontology: 12=business, 34=commerce. Runbook's 13/14
        # correspond to education/transport in this dataset snapshot.
        return str(row.get('topic_number')) in {'12', '34'} and bool(clean(row.get('content_text')))
    return bool(clean(row.get('markdown'))) and (row.get('is_precedent') is True or row.get('category') == 'Commercial')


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
    import pyarrow as pa
    import pyarrow.parquet as pq
    output.mkdir(parents=True, exist_ok=True)
    all_rows, reports = [], {}
    for source, folder in [('phapdien', 'phapdien-moj-gov-vn'), ('anle', 'anle-toaan-gov-vn')]:
        root = dataset_root / folder
        docs, vectors, profile = [], [], {}
        selected_keys = set()
        for kind in ('documents', 'embeddings'):
            total, nulls, schemas = 0, defaultdict(int), {}
            files = sorted(root.glob(f'{kind}-*.parquet'))
            if not files:
                raise FileNotFoundError(f'No {kind} shards in {root}')
            for path in files:
                pf = pq.ParquetFile(path)
                schemas[path.name] = str(pf.schema_arrow)
                for batch in pf.iter_batches(batch_size=512):
                    total += batch.num_rows
                    for name, column in zip(batch.schema.names, batch.columns):
                        nulls[name] += column.null_count
                    if kind == 'documents':
                        for row in batch.to_pylist():
                            if select_document(source, row):
                                docs.append(row)
                                selected_keys.add(key(source, row))
                    else:
                        # Filter before materialising 4096-D Python lists.
                        keys = [batch.column(n).to_pylist() for n in (['subject_id', 'article_id'] if source == 'phapdien' else ['doc_name'])]
                        mask = pa.array([tuple(x) in selected_keys for x in zip(*keys)])
                        vectors.extend(batch.filter(mask).to_pylist())
            profile[kind] = {'rows': total, 'nulls': dict(nulls), 'schemas': schemas, 'shards': len(files)}
        rows, rejected = join_vectors(source, docs, vectors)
        # JSON metadata avoids schema inference dropping heterogeneous keys.
        storage = [{**r, 'metadata': json.dumps(r['metadata'], ensure_ascii=False)} for r in rows]
        pq.write_table(pa.Table.from_pylist(storage), output / f'{source}_filtered.parquet')
        profile.update(selected_documents=len(docs), accepted=len(rows), rejected=rejected,
                       precedent_numbers=sorted(r['article'] for r in rows if r['doc_type'] == 'precedent'))
        reports[source] = profile
        all_rows.extend(rows)
        print(f'{source}: {len(docs)} selected, {len(rows)} accepted, {len(rejected)} rejected', flush=True)
    with (output / 'records.jsonl').open('w', encoding='utf-8') as stream:
        for row in all_rows:
            stream.write(json.dumps({k:v for k,v in row.items() if k != 'embedding'}, ensure_ascii=False) + '\n')
    (output / 'profile.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest = dict(model_id=MODEL_ID, dimension=4096, revision=None, query_prefix=None,
                    passage_prefix='passage:', pooling='mean + L2 (dataset README)',
                    count=len(all_rows), compatibility_verified=False,
                    records_sha256=sha256((output / 'records.jsonl').read_bytes()).hexdigest())
    (output / 'corpus_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return reports
