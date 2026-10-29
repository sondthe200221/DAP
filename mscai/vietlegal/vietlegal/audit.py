"""L1 only verifies citation identity; it never claims entailment."""
import re


def normalize_citations(answer):
    """Canonicalize explicit model IDs only; never infer a supporting source."""
    ids=r'E\d+(?:\s*[,;]\s*E\d+)*'
    pattern=rf'\(\s*{ids}\s*\)|\[\s*{ids}\s*\]'
    return re.sub(pattern,lambda m:' '.join(f'[{eid}]' for eid in re.findall(r'E\d+',m.group())),answer)


def audit_citations(answer, evidence_ids):
    found = set(re.findall(r'\[(E\d+)\]', answer))
    invalid = sorted(found - set(evidence_ids))
    malformed = re.findall(r'\[E[^\]]*\]', answer)
    invalid.extend(x for x in malformed if not re.fullmatch(r'\[E[1-9]\d*\]', x))
    return {'passed': bool(found) and not invalid, 'invalid':invalid,
            'cited':sorted(found), 'semantic_verified':False}


def audit_claims(answer, evidence, auditor=None):
    if auditor is None:
        return {'status':'disabled', 'confidence':None, 'claims':[], 'warning':'NLI chưa được kiểm chứng; mã trích dẫn đúng không chứng minh kết luận đúng.'}
    claims = []
    for claim in re.split(r'(?<=[.!?])\s+|\n+', answer):
        ids = re.findall(r'\[(E[1-9]\d*)\]', claim)
        if not claim.strip():
            continue
        if not ids:
            claims.append({'claim':claim, 'label':'unverified', 'confidence':None})
            continue
        premise = '\n'.join(evidence[k]['excerpt'] for k in ids if k in evidence)
        claims.append({'claim':claim, **auditor.predict(premise, claim)})
    return {'status':'warning' if any(c['label'] != 'entailment' for c in claims) else 'supported',
            'claims':claims, 'confidence':None}
