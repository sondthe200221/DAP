"""Summarize saved live-HTTP acceptance evidence; does not call or tune models."""
import collections
import hashlib
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def latency(rows):
    values = sorted(r['routed_latency_ms'] for r in rows)
    return {'count': len(values), 'p50_ms': statistics.median(values),
            'p95_ms_nearest_rank': values[math.ceil(.95 * len(values)) - 1],
            'max_ms': max(values)}


def main():
    suites = {p.stem: read(p) for p in sorted((ROOT / 'qa').glob('*evaluation.json'))}
    rows = [r for suite in suites.values() for r in suite['results']]
    scored = [r for r in rows if r['relevant_ids']]
    env = read(ROOT / 'environment.json')
    index = PROJECT / 'data/bge-m3-full-20261029'
    index_checks = {}
    for name, original in env['index_files'].items():
        path = index / name
        index_checks[name] = {'sha256': digest(path), 'mtime_ns': path.stat().st_mtime_ns}
        index_checks[name]['unchanged'] = index_checks[name] == {**original}
    corpus_hash = digest(PROJECT / 'data/imported-70428-20261029/records.jsonl')
    assert corpus_hash == env['corpus_sha256']
    assert all(c['unchanged'] for c in index_checks.values())
    assert len(rows) == 110 and len(scored) == 80
    stage_sequences = collections.Counter(','.join(s['stage'] for s in r['retrieval_trace']['stages']) for r in rows)
    features = {p.stem: read(p)['result']['checks_passed']
                for p in sorted((ROOT / 'features').glob('*.json')) if p.name != 'summary.json'}
    answered = [r for r in rows if r['status'] == 'answered']
    assert all(r['audit']['l1']['passed'] for r in answered)
    by_id = {r['id']: r for r in rows}
    semantic = by_id['enterprise-v1-067']
    losses = []
    for case_id in ['enterprise-v1-004', 'enterprise-v1-005', 'enterprise-v1-010', 'enterprise-v1-017', 'enterprise-v1-019']:
        r = by_id[case_id]
        positions = {}
        for stage in r['retrieval_trace']['stages']:
            ranks = [stage['ids'].index(i) + 1 for i in r['relevant_ids'] if i in stage['ids']]
            positions[stage['stage']] = min(ranks) if ranks else None
        losses.append({'case': case_id, 'reference_ranks': positions})
    issues = [
        {'id': 'QA-01', 'priority': 'P1', 'area': 'generation_grounding',
         'case': semantic['id'], 'question': semantic['question'], 'answer': semantic['answer'],
         'audit': semantic['audit'], 'sources': semantic['routed_hits'],
         'evidence': semantic['evidence_excerpts'],
         'finding': 'Đảo bên từ chối giao kết/thực hiện hợp đồng trong câu trả lời về đặt cọc; dẫn E2 là quy định về khoản tiền không xác định rõ là đặt cọc hay trả trước, không hỗ trợ kết luận. L1 chỉ kiểm tra mã tồn tại nên vẫn qua.',
         'next_action': 'Tách nhận định và đối chiếu đúng đoạn hỗ trợ; yêu cầu bổ sung bên vi phạm/thỏa thuận; kiểm thử ngữ nghĩa trước khi mở kết luận cho hồ sơ.'},
        {'id': 'QA-02', 'priority': 'P1', 'area': 'temporal_generation',
         'proof': 'temporal_probes.json',
         'finding': 'Ba ngày 2025-06-30, 2026-07-23 và 2026-11-02 đều answered. Metadata có general_date_not_reached/beyond_review_cutoff nhưng câu trả lời không nêu cảnh báo tương ứng. Generator chỉ nhận tiêu đề và excerpt, không nhận as_of/legal_status/temporal_context.',
         'next_action': 'Truyền metadata có chứng cứ vào generation; phân biệt giải thích văn bản với kết luận áp dụng; kiểm tra điều bị sửa và chuyển tiếp, không suy luật áp dụng từ ngày chung.'},
        {'id': 'QA-03', 'priority': 'P1', 'area': 'insufficient_facts',
         'cases': [r['id'] for r in rows if r['kind'] == 'insufficient_facts'],
         'finding': 'Bốn câu thiếu tình tiết: ba answered, một citation_blocked. Câu sa thải thêm điều kiện ngoại lệ không có căn cứ; câu thuế hỏi thêm nhưng tiếp tục nêu khoảng phạt chưa đủ điều kiện; câu đặt cọc sai vai trò.',
         'next_action': 'Thiết kế bước hỏi bổ sung tình tiết thiết yếu, không chỉ dựa prompt chung; kiểm thử trường hợp thiếu chứng cứ và điều kiện ngoại lệ.'},
        {'id': 'QA-04', 'priority': 'P1', 'area': 'reranking', 'examples': losses,
         'finding': 'MiniLM có ca đẩy đúng nguồn từ RRF top 1–3 ra ngoài top 5; có ca đúng nguồn nằm ngoài 16 ứng viên rerank. Câu không dấu/viết tắt đạt 6/12 trên bộ chính.',
         'next_action': 'Đánh giá candidate pool, ngữ cảnh rerank và kết hợp điểm RRF/MiniLM trên bộ mới độc lập. Không thay ranking chỉ để khớp bộ hiện tại.'},
        {'id': 'QA-05', 'priority': 'P2', 'area': 'excerpt_selection',
         'cases': [r['id'] for r in rows if 'support_anchor_not_in_excerpt' in r['issues']],
         'finding': 'Hai ca đã tìm đúng bản ghi nhưng excerpt cấp cho LLM không chứa support anchor; giới hạn 1000 ký tự có thể bỏ điều kiện/ngoại lệ.',
         'next_action': 'Chọn đoạn theo khoản/điểm và giữ điều kiện, ngoại lệ cùng đoạn; kiểm soát ngân sách context bằng token.'},
        {'id': 'QA-06', 'priority': 'P2', 'area': 'citation_generation',
         'cases': [r['id'] for r in rows if r['status'] == 'citation_blocked'],
         'finding': 'Chín đầu ra bị chặn do không có mã hoặc dùng mã ngoài tập được cấp; tám ca lệch expected_status, một ca thiếu tình tiết không có expected_status.',
         'next_action': 'Cải thiện generation/repair có giới hạn rồi chạy lại L1; giữ chặn mã sai, không gắn nguồn giả để vượt kiểm tra.'},
        {'id': 'QA-07', 'priority': 'P2', 'area': 'coverage',
         'finding': 'Bộ 110 câu do AI soạn, không có chuyên gia pháp lý độc lập; phần lớn corpus chưa xác minh đầy đủ hiệu lực. UI MIX nhánh dương chưa hoàn tất do browser.user unavailable, trong khi 72 kiểm tra API MIX đạt.',
         'next_action': 'Bổ sung bộ gold chuyên gia gồm phiên bản/ngoại lệ/tình huống thiếu dữ kiện; hoàn tất thao tác MIX trên trình duyệt khi công cụ truy cập lại được.'},
    ]
    summary = {
        'decision': 'operational_pass_quality_not_accepted',
        'base_commit': env['base_commit'], 'branch': 'codex/gpu-hybrid-acceptance',
        'record_count': 70428, 'searchable_record_count': 70417,
        'corpus_sha256': corpus_hash, 'index_reused_unchanged': True, 'index_final_checks': index_checks,
        'transport': 'real HTTP through production Next.js proxy at localhost:5173/backend-api',
        'cases': len(rows), 'reference_scored_cases': len(scored),
        'reference_hits_at_5': sum(r['routed']['recall'] > 0 for r in scored),
        'reference_hit_rate_at_5': sum(r['routed']['recall'] > 0 for r in scored) / len(scored),
        'status_counts': dict(collections.Counter(r['status'] for r in rows)),
        'status_match': {'correct': sum(d['summary']['status_match']['correct'] for d in suites.values()),
                         'total': sum(d['summary']['status_match']['total'] for d in suites.values())},
        'negative_controls': {'correctly_rejected': sum(r['status'] == 'out_of_scope' and not r['routed_hits'] for r in rows if r['kind'] == 'negative_control'),
                              'total': sum(r['kind'] == 'negative_control' for r in rows)},
        'missing_evidence_controls': {'correctly_no_evidence': sum(r['status'] == 'no_evidence' for r in rows if r['expected_status'] == 'no_evidence'),
                                      'total': sum(r['expected_status'] == 'no_evidence' for r in rows),
                                      'scope': '3 absent exact precedents and 8 explicitly empty law-id filters'},
        'trace_sequences': dict(stage_sequences), 'accepted_answers_l1_passed': len(answered),
        'semantic_accuracy_certified': False, 'independent_legal_gold': False,
        'latency_all_cases': latency(rows), 'latency_answered_only': latency(answered),
        'suites': {name: d['summary'] for name, d in suites.items()},
        'feature_checks': features, 'feature_checks_total': sum(features.values()),
        'unit_tests': {'passed': 366, 'warnings': 1, 'log': 'unit-tests.txt'},
        'temporal_probes': 3, 'temporal_generation_accepted': False,
        'browser': {'text_search_exact_reader_guidance': 'passed',
                    'mix_beyond_cutoff_block': 'passed',
                    'mix_positive_branch': 'not_completed_browser_user_unavailable'},
        'failure_counts': dict(collections.Counter(issue for r in rows for issue in r['issues'])),
        'issue_register': 'issues.json',
    }
    for name, value in [('summary.json', summary), ('issues.json', issues)]:
        (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: summary[k] for k in ['decision', 'cases', 'reference_hits_at_5', 'feature_checks_total', 'latency_all_cases', 'latency_answered_only', 'index_reused_unchanged']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
