import hashlib
import re
import unicodedata


def normalize_question(text):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', text).casefold()).strip()


def metrics(retrieved, relevant, k=5):
    if not relevant:
        raise ValueError('Retrieval metrics require relevant documents; score out-of-scope separately')
    ranked = list(dict.fromkeys(retrieved))[:k]
    return {'recall':len(set(ranked) & set(relevant))/len(set(relevant)),
            'mrr':next((1/(i+1) for i,x in enumerate(ranked) if x in relevant), 0.0)}


def validate_splits(splits):
    seen = {}
    for name, rows in splits.items():
        for row in rows:
            normalized = normalize_question(row['question'])
            if normalized in seen and seen[normalized] != name:
                raise ValueError(f'Duplicate question in {seen[normalized]} and {name}')
            seen[normalized] = name


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
