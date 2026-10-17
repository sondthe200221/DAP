"""Compare an isolated hash-verified ETL run with the deployed baseline."""
import argparse
from collections import Counter
import json
from pathlib import Path


def read(path):
    return {r['id']: r for r in map(json.loads, path.read_text(encoding='utf-8').splitlines())}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--baseline', type=Path, default=Path('data/processed'))
    p.add_argument('--candidate', type=Path, default=Path('data/hash-verified'))
    p.add_argument('--output', type=Path, default=Path('reports/hash_reconciliation.json'))
    args = p.parse_args()
    before = read(args.baseline / 'records.jsonl')
    after = read(args.candidate / 'records.jsonl')
    old_profile = json.loads((args.baseline / 'profile.json').read_text(encoding='utf-8'))
    new_profile = json.loads((args.candidate / 'profile.json').read_text(encoding='utf-8'))
    quarantined = {r['id'] for r in old_profile['phapdien']['rejected']}
    report = {
        'status': 'candidate_only_not_deployed',
        'algorithm': 'SHA256(raw content_text UTF-8).hexdigest()[:32]',
        'baseline_count': len(before), 'candidate_count': len(after),
        'recovered_from_quarantine': sorted(quarantined & after.keys()),
        'added_ids': sorted(after.keys() - before.keys()),
        'removed_ids': sorted(before.keys() - after.keys()),
        'rejection_counts': dict(Counter(r['reason'] for r in new_profile['phapdien']['rejected'])),
        'remaining_rejections': new_profile['phapdien']['rejected'],
        'note': 'Existing Qdrant index still belongs to baseline. Do not mix candidate manifest with it.',
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if not isinstance(v,list)}, ensure_ascii=False))
