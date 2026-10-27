"""Check a proposed corpus against the current serving corpus without replacing it."""
import argparse
import json
from pathlib import Path
import sys

import yaml
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prepare_corpus import verify_corpus
from vietlegal.pipeline import Pipeline
from vietlegal.retrieval import read_records
from vietlegal.official import read_official_laws

ROOT=Path(__file__).resolve().parents[1]


def run(current, candidate):
    old_count, new_count=verify_corpus(current),verify_corpus(candidate)
    old=read_records(current/'records.jsonl'); new=read_records(candidate/'records.jsonl')
    old_ids={r['id'] for r in old}; new_ids={r['id'] for r in new}
    if old_ids-new_ids: raise ValueError(f'Candidate removes {len(old_ids-new_ids)} existing records')
    cfg=yaml.safe_load((ROOT/'config.yaml').read_text(encoding='utf-8'))
    official=[json.loads((ROOT/path).read_text(encoding='utf-8')) for path in cfg['data'].get('official_precedents',[])]
    for path in cfg['data'].get('official_laws',[]): official.extend(read_official_laws(ROOT/path))
    engine=Pipeline(new+official,cfg)
    cases=[
        ('Mức phạt vi phạm hợp đồng thương mại tối đa là bao nhiêu?', 'Điều 34.11.LQ.301'),
        ('Doanh nghiệp sa thải người lao động khi nào?', 'Điều 20.2.LQ.125'),
        ('Người lao động đơn phương chấm dứt hợp đồng cần báo trước bao lâu?', 'Điều 20.2.LQ.35'),
        ('Thời gian thử việc tối đa bao lâu?', 'Điều 20.2.LQ.25'),
    ]
    if engine.has_tax:
        cases.append(('Khai khống thuế bị phạt như thế nào?', 'Điều 33.4.LQ.142'))
    results=[]
    for question, expected in cases:
        response=engine.answer(question)
        hits=list(response['evidence'].values())
        actual=hits[0]['article'] if hits else None
        if response['status']!='evidence_only' or actual!=expected:
            raise ValueError(f'Candidate failed regression for {question}: {actual}')
        results.append({'question':question,'expected_article':expected,'top_article':actual})
    for number in ('44/2021/AL','67/2023/AL'):
        response=engine.answer('Tra cứu Án lệ '+number)
        if len(response['evidence'])!=1 or next(iter(response['evidence'].values()))['article']!=number:
            raise ValueError(f'Candidate failed official precedent lookup: {number}')
    return {'current_records':old_count,'candidate_records':new_count,
            'retained_current_ids':len(old_ids & new_ids),'new_ids':len(new_ids-old_ids),
            'candidate_sha256':json.loads((candidate/'corpus_manifest.json').read_text())['records_sha256'],
            'regressions':results,'official_precedent_lookups':'passed',
            'legal_correctness_verified':False,'diagnostic_only':True}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--current',type=Path,default=ROOT/'data/processed')
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    result=run(args.current,args.candidate)
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
