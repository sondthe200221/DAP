"""Rank-based fusion and local retrieval with explicit embedding provenance."""
from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata

import numpy as np
from rank_bm25 import BM25Okapi


def tokenize(text, tokenizer='regex'):
    text = unicodedata.normalize('NFC', text).lower()
    if tokenizer == 'underthesea':
        from underthesea import word_tokenize
        return word_tokenize(text)
    if tokenizer != 'regex':
        raise ValueError('Unknown tokenizer')
    return re.findall(r'\w+', text)


def matches(row, filters):
    for field,expected in (filters or {}).items():
        actual=row.get(field,row.get('metadata',{}).get(field))
        choices=expected if isinstance(expected,(list,tuple,set)) else (expected,)
        if field=='topic_number':
            if str(actual) not in {str(choice) for choice in choices}: return False
        elif actual not in choices: return False
    return True


class BM25Retriever:
    def __init__(self, records, tokenizer='regex'):
        self.records = records
        self.tokenizer = tokenizer
        tokens = [tokenize(' '.join(str(r.get(k) or '') for k in ('law_name','article','article_title','content')), tokenizer) for r in records]
        self.index = BM25Okapi(tokens) if tokens and any(tokens) else None
        self.title_tokens = [set(tokenize(str(r.get('article_title') or ''), tokenizer))
                             - {'điều'} for r in records]

    def search(self, question, top_k=5, filters=None):
        if top_k < 1 or top_k > 100:
            raise ValueError('top_k must be between 1 and 100')
        if self.index is None:
            return []
        query = tokenize(question, self.tokenizer)
        scores = self.index.get_scores(query)
        query_terms = set(query) - {'điều'}
        # A concise article heading should not lose to a long judgment that
        # happens to repeat the query many times. Keep BM25 as the recall arm.
        title_coverage = [len(query_terms & title) / len(title) if title else 0
                          for title in self.title_tokens]
        ranked = [float(score) / 10 + 5 * coverage
                  for score, coverage in zip(scores, title_coverage)]
        eligible = [i for i,r in enumerate(self.records) if matches(r, filters) and ranked[i] > 0]
        eligible.sort(key=lambda i: (-ranked[i], self.records[i]['id']))
        return [{**self.records[i], 'score':ranked[i], 'retrieval_source':'bm25'} for i in eligible[:top_k]]


def rrf(branches, k=60, top_k=5):
    if k < 1:
        raise ValueError('rrf k must be positive')
    scores, rows = defaultdict(float), {}
    for branch in branches:
        seen = set()
        for row in branch:
            if row['id'] in seen:
                continue
            seen.add(row['id'])
            scores[row['id']] += 1 / (k + len(seen))
            rows[row['id']] = row
    ids = sorted(scores, key=lambda item: (-scores[item], item))[:top_k]
    return [{**rows[item], 'score':scores[item], 'retrieval_source':'hybrid'} for item in ids]


def validate_dense_gate(manifest, report):
    required = ('model_id', 'revision', 'query_prefix', 'dimension', 'records_sha256')
    if not all(manifest.get(k) is not None for k in required):
        raise ValueError('Dense blocked: missing model revision/query prefix/corpus provenance')
    if report.get('passed') is not True or any(report.get(k) != manifest.get(k) for k in required):
        raise ValueError('Dense blocked: compatibility report absent or stale')
    if report.get('pairs_tested', 0) < 5 or report.get('mean_positive_cosine', -1) <= report.get('mean_negative_cosine', 1):
        raise ValueError('Dense blocked: insufficient positive/negative compatibility measurements')


class DenseRetriever:
    def __init__(self, records, config, corpus_manifest):
        from qdrant_client import QdrantClient
        report = json.loads(Path(config['compatibility_report']).read_text(encoding='utf-8'))
        validate_dense_gate(corpus_manifest, report)
        index_manifest = json.loads((Path(config['path']) / 'index_manifest.json').read_text())
        if index_manifest['records_sha256'] != corpus_manifest['records_sha256']:
            raise ValueError('Stale Qdrant index')
        from sentence_transformers import SentenceTransformer
        self.encoder = SentenceTransformer(config['model_path'], device='cpu', local_files_only=True, trust_remote_code=False,
                                           model_kwargs={'attn_implementation':'sdpa'})
        self.client = QdrantClient(path=config['path'])
        self.rows = {r['id']:r for r in records}
        self.prefix = corpus_manifest['query_prefix']
        self.collection = 'vietlegal'

    def search(self, question, top_k=5, filters=None):
        from qdrant_client import models
        vector = self.encoder.encode(question, prompt=self.prefix, normalize_embeddings=True).tolist()
        if len(vector) != 4096 or not np.isfinite(vector).all():
            raise ValueError('Invalid query vector')
        conditions = [models.FieldCondition(key=k, match=models.MatchAny(any=list(v)) if isinstance(v,(list,tuple,set)) else models.MatchValue(value=v)) for k,v in (filters or {}).items()]
        hits = self.client.query_points(collection_name=self.collection, query=vector, limit=top_k,
                                       query_filter=models.Filter(must=conditions) if conditions else None).points
        return [{**self.rows[h.payload['record_id']], 'score':h.score, 'retrieval_source':'dense'} for h in hits]


def read_records(path):
    with Path(path).open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]
