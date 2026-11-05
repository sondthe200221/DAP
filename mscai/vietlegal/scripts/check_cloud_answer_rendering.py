"""Replay captured real HF drafts/reviews through the current answer renderer.

This does not call a model or certify the legal merits of its judgments.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from vietlegal.conversation import Draft,Review,render_reviewed_answer


if __name__=='__main__':
    files=sorted((ROOT/'data/runtime/cloud-acceptance-trace').glob('*.json'),key=lambda p:p.stat().st_mtime)
    judges=[p for p in files if p.name.startswith('judge-')][-2:]
    checks=[]
    for judge in judges:
        generation=next(p for p in reversed(files[:files.index(judge)]) if p.name.startswith('generation-'))
        draft=Draft.model_validate(json.loads(json.loads(generation.read_text(encoding='utf-8'))['content']))
        review=Review.model_validate(json.loads(json.loads(judge.read_text(encoding='utf-8'))['content']))
        status,answer,accepted=render_reviewed_answer(draft,review)
        expected='\n\n'.join(c.text+' '+' '.join('['+i+']' for i in c.source_ids) for c in draft.claims if c.id in accepted)
        checks.append({'passed':status=='answered' and answer==expected,
            'status':status,'published_claims':len(accepted),'answer':answer,
            'unreviewed_note_present_in_draft':bool(draft.clarification),
            'capture_sha256':[hashlib.sha256(p.read_bytes()).hexdigest() for p in (generation,judge)]})
    result={'passed':len(checks)==2 and all(c['passed'] for c in checks),'checks':checks,
        'real_hf_outputs_replayed':True,'new_inference_performed':False,'render_host_tested':False}
    (ROOT/'reports/upgrade/cloud-answer-rendering.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='checks'}))
    if not result['passed']:raise SystemExit(1)
