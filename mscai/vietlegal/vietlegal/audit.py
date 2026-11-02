"""L1 only verifies citation identity; it never claims entailment."""
import re
import math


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


def extract_claims(answer):
    """Keep trailing citations with their sentence, including a separate citation line."""
    lines=[]
    for line in normalize_citations(answer).splitlines():
        line=line.strip()
        if not line:continue
        if re.fullmatch(r'(?:\[E[1-9]\d*\][\s.,;]*)+',line) and lines:
            lines[-1]+=' '+line
        else:lines.append(line)
    claims=[]
    for line in lines:
        line=re.sub(r'^\s*(?:[-*•]\s+|\d+[.)]\s+)','',line)
        for part in re.split(r'(?<=[.!?])\s+(?!\[E[1-9]\d*\])',line):
            clean=re.sub(r'\[E[1-9]\d*\]','',part).replace('**','').strip(' \t.;')
            if not clean:continue
            if re.fullmatch(r'(?:Căn cứ pháp lý|Kết luận|Giải thích|Điều kiện áp dụng|Thông tin cần bổ sung|Các trường hợp sau)\s*:',clean,re.I):continue
            claims.append({'claim':part,'text':clean,'source_ids':list(dict.fromkeys(re.findall(r'\[(E[1-9]\d*)\]',part)))})
    return claims


def audit_claims(answer, evidence, auditor=None, config=None):
    config=config or {}
    enforce=config.get('policy','advisory')=='enforce'
    if auditor is None:
        return {'status':'disabled', 'confidence':None, 'claims':[], 'decision':'block' if enforce else 'advisory',
                'warning':'NLI chưa được kiểm chứng; mã trích dẫn đúng không chứng minh kết luận đúng.'}
    claims = []
    extracted=extract_claims(answer)
    max_claims=config.get('max_claims',12)
    remaining=config.get('max_pairs',24)
    overflow=len(extracted)>max_claims
    for entry in extracted[:max_claims]:
        claim=entry['claim'];ids=entry['source_ids']
        if not ids:
            clarification=bool(re.fullmatch(r'(?:Chưa đủ (?:thông tin|dữ kiện|căn cứ) để (?:kết luận|trả lời)|Vui lòng (?:bổ sung|cung cấp) [^.!?]+)[.!?]?',entry['text'],re.I))
            claims.append({**entry,'label':'clarification' if clarification else 'unverified', 'confidence':None,'reason':'uncited'})
            continue
        if any(k not in evidence for k in ids):
            claims.append({**entry,'label':'unverified','confidence':None,'reason':'unknown_source'});continue
        premise = '\n\n'.join(evidence[k]['excerpt'] for k in ids)
        prediction=auditor.predict_with_budget(premise,entry['text'],remaining) if hasattr(auditor,'predict_with_budget') else auditor.predict(premise,entry['text'])
        confidence=prediction.get('confidence')
        if prediction.get('label') not in {'entailment','neutral','contradiction','unverified'} or confidence is None or not math.isfinite(confidence) or not 0<=confidence<=1:
            raise ValueError('Invalid NLI prediction')
        used=prediction.get('evaluated_pairs',1)
        if not isinstance(used,int) or used<0 or used>remaining:raise ValueError('Invalid NLI pair budget')
        remaining-=used
        claims.append({**entry,**prediction})
    def supported(c):
        return c['label']=='clarification' or (c['label']=='entailment' and c['confidence']>=config.get('entailment_threshold',.8))
    passed=bool(claims) and not overflow and all(supported(c) for c in claims)
    for c in claims:
        c['accepted']=supported(c)
        if c['label']=='entailment' and not c['accepted']:c['reason']='below_entailment_threshold'
    return {'status':'supported' if passed else 'warning','decision':'pass' if passed else ('block' if enforce else 'advisory'),
            'claims':claims,'confidence':None,'coverage_complete':not overflow,'claim_count':len(extracted),
            'evaluated_pairs':config.get('max_pairs',24)-remaining,
            'experimental':True,'confidence_calibrated':False,'legal_validity_certified':False,
            'warning':'Đối chiếu tự động với đoạn nguồn; không xác nhận hiệu lực hoặc luật áp dụng cho hồ sơ.'}
