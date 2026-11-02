"""Inspect the three PhoBERT hooks without loading/training a new model.

Rule probes are new agent-authored diagnostics. Ranking comparisons replay the
saved real-HTTP stage IDs, not new model inference. NLI contract injection is
explicitly a test double and provides no estimate of PhoBERT quality.
"""
import collections
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT))
from vietlegal.audit import audit_citations
from vietlegal.domains import fold
from vietlegal.pipeline import Pipeline, rule_scope


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def count_scopes(rows):
    return {'cases': len(rows), 'accepted_domain': sum(r['domain_ok'] for r in rows),
            'legal_scope_correct': sum(r['legal_scope_ok'] for r in rows),
            'legal_rejected': sum(r['expected'] != ['out_of_scope'] and r['predicted'] == 'out_of_scope' for r in rows),
            'nonlegal_accepted': sum(r['expected'] == ['out_of_scope'] and r['predicted'] != 'out_of_scope' for r in rows)}


def classification():
    path = HERE / 'classification_probes.json'
    seeds = read(path)
    rows = []
    for variant, transform in [('original', lambda q: q), ('unaccented', fold)]:
        for seed in seeds['cases']:
            q = transform(seed['question'])
            start = perf_counter()
            actual = rule_scope(q)
            rows.append({**seed, 'variant': variant, 'question': q, 'predicted': actual,
                         'domain_ok': actual in seed['expected'],
                         'legal_scope_ok': (actual == 'out_of_scope') == (seed['expected'] == ['out_of_scope']),
                         'elapsed_ms': (perf_counter() - start) * 1000})
    return {'seed_sha256': sha(path), 'expert_reviewed': False, 'phobert_inference_performed': False,
            'summaries': {v: count_scopes([r for r in rows if r['variant'] == v]) for v in ['original', 'unaccented']},
            'results': rows,
            'exploratory_unscored': [{'question': q, 'predicted': rule_scope(q)} for q in seeds['exploratory_unscored']]}


def ranking():
    rows = []
    files = sorted((PROJECT / 'reports/gpu_hybrid_20261102/qa').glob('*evaluation.json'))
    for path in files:
        suite = read(path)
        assert suite['pipeline_code_sha256'] == sha(PROJECT / 'vietlegal/pipeline.py')
        assert suite['config_sha256'] == sha(PROJECT / 'config.bge.yaml')
        for r in suite['results']:
            if not r['relevant_ids']:
                continue
            stages = {s['stage']: s for s in r['retrieval_trace']['stages']}
            if 'rrf' not in stages:
                continue
            relevant = set(r['relevant_ids'])
            def metric(stage, k=5):
                ids = stages[stage]['ids'][:k]
                return {'hit': bool(relevant.intersection(ids)),
                        'mrr': next((1 / (i + 1) for i, value in enumerate(ids) if value in relevant), 0)}
            entry = {'id': r['id'], 'question': r['question'], 'kind': r['kind'],
                     'relevant_ids': r['relevant_ids'], 'retrieval_ms': {s: stages[s]['elapsed_ms'] for s in stages},
                     'metrics': {s: metric(s) for s in ['bm25', 'bge', 'rrf', 'minilm']},
                     'rrf_pool_16_has_reference': metric('rrf', 16)['hit'],
                     'rrf_pool_60_has_reference': metric('rrf', 60)['hit']}
            assert stages['minilm']['ids'][:5] == [h['id'] for h in r['routed_hits']]
            entry['rank_positions'] = {name: min((stage['ids'].index(i) + 1 for i in relevant if i in stage['ids']), default=None)
                                       for name, stage in stages.items()}
            rows.append(entry)
    def group(items):
        return {'count': len(items),
                'stages': {name: {'hit_at_5_count': sum(r['metrics'][name]['hit'] for r in items),
                                 'mrr_at_5': sum(r['metrics'][name]['mrr'] for r in items) / len(items)}
                           for name in ['bm25', 'bge', 'rrf', 'minilm']},
                'rerank_gained': sum(not r['metrics']['rrf']['hit'] and r['metrics']['minilm']['hit'] for r in items),
                'rerank_lost': sum(r['metrics']['rrf']['hit'] and not r['metrics']['minilm']['hit'] for r in items),
                'reference_in_pool_16': sum(r['rrf_pool_16_has_reference'] for r in items),
                'reference_in_pool_60': sum(r['rrf_pool_60_has_reference'] for r in items)}
    return {'method': 'Replay IDs measured in previous real-HTTP run; no reranker re-inference, no production changes',
            'same_pipeline_and_config_hashes': True, 'phobert_inference_performed': False,
            'expert_reviewed': False, 'overall_hybrid_only': group(rows),
            'by_kind': {kind: group([r for r in rows if r['kind'] == kind]) for kind in sorted({r['kind'] for r in rows})},
            'excluded_exact_reference_cases': 2, 'results': rows}


def nli_contract():
    wanted = {'deposit': '702eee6c732f95d9d2e5d484237d0b39', 'penalty': 'b15f0c3e3c26e2c9f70076f1b68f7778'}
    found = {}
    with (PROJECT / 'data/imported-70428-20261029/records.jsonl').open(encoding='utf-8') as source:
        for line in source:
            r = json.loads(line)
            if r['id'] in wanted.values():
                found[r['id']] = r
            if len(found) == len(wanted):
                break
    # Labels are textual diagnostic expectations, not legal applicability gold.
    seeds = [
        ('T01', 'deposit', 'entailment', 'Nếu bên đặt cọc từ chối giao kết, thực hiện hợp đồng thì tài sản đặt cọc thuộc về bên nhận đặt cọc, trừ trường hợp có thỏa thuận khác.'),
        ('T02', 'deposit', 'contradiction', 'Nếu bên đặt cọc từ chối giao kết, thực hiện hợp đồng thì bên nhận đặt cọc phải trả lại tài sản và thêm khoản tương đương, trừ trường hợp có thỏa thuận khác.'),
        ('T03', 'deposit', 'entailment', 'Nếu bên nhận đặt cọc từ chối giao kết, thực hiện hợp đồng thì phải trả cho bên đặt cọc tài sản đặt cọc và một khoản tiền tương đương, trừ trường hợp có thỏa thuận khác.'),
        ('T04', 'deposit', 'contradiction', 'Nếu bên nhận đặt cọc từ chối giao kết, thực hiện hợp đồng thì được giữ tài sản đặt cọc, trừ trường hợp có thỏa thuận khác.'),
        ('T05', 'deposit', 'neutral', 'Bên đặt cọc phải nộp đơn trong vòng 15 ngày để được trả tiền.'),
        ('T06', 'deposit', 'neutral', 'Quy định trong đoạn này chắc chắn còn hiệu lực và áp dụng cho hồ sơ tại ngày 02/11/2026.'),
        ('T07', 'penalty', 'entailment', 'Mức phạt không quá 8% giá trị phần nghĩa vụ hợp đồng bị vi phạm, trừ trường hợp quy định tại Điều 266.'),
        ('T08', 'penalty', 'contradiction', 'Mức phạt được phép tới 80% giá trị phần nghĩa vụ hợp đồng bị vi phạm theo quy tắc thông thường, không cần thuộc trường hợp Điều 266.'),
        ('T09', 'penalty', 'contradiction', 'Mức phạt luôn được tính trên toàn bộ giá trị hợp đồng kể cả khi chỉ vi phạm một phần.'),
        ('T10', 'penalty', 'contradiction', 'Mức phạt không quá 8% và không có bất kỳ ngoại lệ nào.'),
        ('T11', 'penalty', 'neutral', 'Doanh nghiệp phải nộp hồ sơ yêu cầu phạt tại cơ quan thuế.'),
        ('T12', 'penalty', 'entailment', 'Mức phạt hoặc tổng mức phạt đối với nhiều vi phạm do các bên thỏa thuận trong hợp đồng, có giới hạn và ngoại lệ theo đoạn nguồn.'),
    ]
    cases = []
    for name, key, label, claim in seeds:
        r = found[wanted[key]]
        answer = claim + ' [E1]'
        cases.append({'id': name, 'source_id': r['id'], 'source_url': r['source_url'],
                      'premise': r['content'], 'premise_sha256': hashlib.sha256(r['content'].encode()).hexdigest(),
                      'answer': answer, 'expected_textual_relation': label,
                      'l1': audit_citations(answer, {'E1'}), 'reviewed': False,
                      'reserved_diagnostic_not_for_training': True})
    penalty = found[wanted['penalty']]
    c = {'retrieval': {'mode': 'bm25', 'tokenizer': 'regex', 'candidate_k': 15},
         'generation': {'mode': 'extractive', 'max_evidence_chars': 2000},
         'classifier': {'enabled': False}, 'reranker': {'enabled': False}, 'nli': {'enabled': False}}
    bad_answer = next(r['answer'] for r in cases if r['id'] == 'T08')
    pipeline = Pipeline([penalty], c, generator=lambda q, e: bad_answer)
    class TestDoubleNLI:
        def predict(self, premise, claim):
            return {'label': 'contradiction', 'confidence': .99}
    pipeline.nli = TestDoubleNLI()
    contract = pipeline.answer('Mức phạt vi phạm hợp đồng thương mại tối đa bao nhiêu?')
    assert contract['status'] == 'answered' and contract['audit']['l2']['status'] == 'warning'
    return {'phobert_inference_performed': False, 'expert_reviewed': False,
            'cases': cases, 'l1_passed': sum(r['l1']['passed'] for r in cases),
            'textual_negative_cases_passing_l1': sum(r['l1']['passed'] and r['expected_textual_relation'] != 'entailment' for r in cases),
            'contract_test': {'method': 'Explicit injected NLI test double, not a trained model or measured NLI accuracy',
                              'predicted': 'contradiction', 'confidence': .99,
                              'pipeline_status': contract['status'], 'audit': contract['audit']},
            'observed_real_generation_case': 'reports/gpu_hybrid_20261102/qa/main_evaluation.json#enterprise-v1-067'}


def main():
    artifacts = {}
    for task in ['classifier', 'reranker', 'nli']:
        root = PROJECT / 'models' / ('phobert_' + task)
        artifacts[task] = {'path': str(root), 'exists': root.is_dir(),
                           'weights': [str(p.relative_to(root)) for p in root.rglob('*')
                                       if p.is_file() and (p.suffix == '.safetensors' or p.name == 'pytorch_model.bin')] if root.is_dir() else []}
    value = {'phobert_artifacts': artifacts,
             'classification': classification(), 'ranking': ranking(), 'nli': nli_contract(),
             'runtime_configuration_changed': False, 'training_performed': False,
             'code_sha256': {name: sha(PROJECT / name) for name in ['vietlegal/pipeline.py', 'vietlegal/audit.py', 'vietlegal/domains.py', 'vietlegal/local_models.py', 'config.bge.yaml']}}
    with (HERE / 'diagnosis.json').open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    print(json.dumps({'classification': value['classification']['summaries'],
                      'ranking': value['ranking']['overall_hybrid_only'],
                      'nli': {'l1_passed': value['nli']['l1_passed'], 'textual_negative_cases_passing_l1': value['nli']['textual_negative_cases_passing_l1'],
                              'contract_status': value['nli']['contract_test']['pipeline_status']},
                      'phobert_artifacts': artifacts}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
