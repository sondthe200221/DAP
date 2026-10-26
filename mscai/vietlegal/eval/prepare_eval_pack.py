"""Make traceable evaluation drafts; human/expert gold must be separate."""
import json
import re
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vietlegal.evaluation import validate_splits
from vietlegal.retrieval import read_records


BUSINESS = [
    ('Doanh nghiệp có những nghĩa vụ cơ bản nào?', 'Điều 12.1.LQ.8', 'pilot'),
    ('Ai có quyền thành lập và quản lý doanh nghiệp?', 'Điều 12.1.LQ.17', 'pilot'),
    ('Hợp đồng ký trước khi đăng ký doanh nghiệp được xử lý thế nào?', 'Điều 12.1.LQ.18', 'pilot'),
    ('Hồ sơ đăng ký công ty trách nhiệm hữu hạn gồm gì?', 'Điều 12.1.LQ.21', 'pilot'),
    ('Hồ sơ đăng ký công ty cổ phần gồm những tài liệu nào?', 'Điều 12.1.LQ.22', 'pilot'),
    ('Điều lệ công ty cần quy định những nội dung gì?', 'Điều 12.1.LQ.24', 'pilot'),
    ('Trình tự đăng ký doanh nghiệp diễn ra thế nào?', 'Điều 12.1.LQ.26', 'pilot'),
    ('Khi nào công ty được cấp giấy chứng nhận đăng ký doanh nghiệp?', 'Điều 12.1.LQ.27', 'pilot'),
    ('Công ty thay đổi nội dung giấy chứng nhận đăng ký doanh nghiệp phải làm gì?', 'Điều 12.1.LQ.30', 'pilot'),
    ('Những tài sản nào được dùng để góp vốn vào công ty?', 'Điều 12.1.LQ.34', 'pilot'),
    ('Định giá tài sản góp vốn vào doanh nghiệp theo cách nào?', 'Điều 12.1.LQ.36', 'pilot'),
    ('Cổ đông phổ thông của công ty cổ phần có quyền gì?', 'Điều 12.1.LQ.115', 'pilot'),
    ('Tên doanh nghiệp bị cấm trong những trường hợp nào?', 'Điều 12.1.LQ.38', 'heldout'),
    ('Công ty trách nhiệm hữu hạn hai thành viên góp vốn khi thành lập ra sao?', 'Điều 12.1.LQ.47', 'heldout'),
    ('Biên bản họp hội đồng thành viên công ty cần ghi gì?', 'Điều 12.1.LQ.60', 'heldout'),
    ('Nghị quyết của hội đồng thành viên công ty có hiệu lực khi nào?', 'Điều 12.1.LQ.62', 'heldout'),
    ('Chủ sở hữu công ty một thành viên có nghĩa vụ gì?', 'Điều 12.1.LQ.77', 'heldout'),
    ('Cổ đông sáng lập công ty cổ phần bị hạn chế chuyển nhượng cổ phần thế nào?', 'Điều 12.1.LQ.120', 'heldout'),
]

COMMERCE = [
    ('Hợp đồng mua bán hàng hóa trong thương mại phải có hình thức nào?', 'Điều 34.11.LQ.24', 'pilot'),
    ('Thế nào là mua bán hàng hóa quốc tế trong thương mại?', 'Điều 34.11.LQ.27', 'pilot'),
    ('Bên bán trong hợp đồng thương mại giao hàng ở địa điểm nào?', 'Điều 34.11.LQ.35', 'pilot'),
    ('Hàng hóa không phù hợp với hợp đồng thương mại được xác định thế nào?', 'Điều 34.11.LQ.39', 'pilot'),
    ('Khi hàng hóa không phù hợp hợp đồng thương mại, bên bán chịu trách nhiệm gì?', 'Điều 34.11.LQ.40', 'pilot'),
    ('Bên mua trong hợp đồng thương mại có thể ngừng thanh toán khi nào?', 'Điều 34.11.LQ.51', 'pilot'),
    ('Rủi ro trong hợp đồng thương mại chuyển giao khi có địa điểm giao hàng xác định lúc nào?', 'Điều 34.11.LQ.57', 'pilot'),
    ('Có những chế tài nào khi vi phạm hợp đồng thương mại?', 'Điều 34.11.LQ.292', 'pilot'),
    ('Trường hợp nào được miễn trách nhiệm vi phạm hợp đồng thương mại?', 'Điều 34.11.LQ.294', 'pilot'),
    ('Phạt vi phạm hợp đồng thương mại có cần thỏa thuận trước không?', 'Điều 34.11.LQ.300', 'pilot'),
    ('Mức phạt vi phạm hợp đồng thương mại bị giới hạn thế nào?', 'Điều 34.11.LQ.301', 'pilot'),
    ('Bồi thường thiệt hại trong hợp đồng thương mại bao gồm những khoản nào?', 'Điều 34.11.LQ.302', 'pilot'),
    ('Khi nào quyền sở hữu hàng hóa chuyển từ bên bán sang bên mua trong thương mại?', 'Điều 34.11.LQ.62', 'heldout'),
    ('Bên bị vi phạm hợp đồng thương mại có nghĩa vụ hạn chế tổn thất thế nào?', 'Điều 34.11.LQ.305', 'heldout'),
    ('Chậm thanh toán trong thương mại có phải trả lãi không?', 'Điều 34.11.LQ.306', 'heldout'),
    ('Phạt vi phạm và bồi thường thiệt hại trong hợp đồng thương mại áp dụng cùng nhau khi nào?', 'Điều 34.11.LQ.307', 'heldout'),
    ('Hủy bỏ hợp đồng thương mại có hậu quả pháp lý gì?', 'Điều 34.11.LQ.314', 'heldout'),
    ('Thời hiệu khởi kiện tranh chấp thương mại là bao lâu?', 'Điều 34.11.LQ.319', 'heldout'),
]

NEGATIVE_PILOT = [
    ('Tra cứu Án lệ 44/2021/AL: văn bản nào là nguồn chính thức?', 'precedent'),
    ('Thời tiết ngày mai ở Hà Nội thế nào?', 'out_of_scope'),
    ('Cách nấu phở bò tại nhà?', 'out_of_scope'),
    ('Viết một bài thơ về mùa thu.', 'out_of_scope'),
    ('Kết quả bóng đá tối qua?', 'out_of_scope'),
    ('Tỷ giá đô la hôm nay?', 'out_of_scope'),
]
NEGATIVE_HELDOUT = [
    ('Án lệ 67/2023/AL có nội dung được công bố nào?', 'precedent'),
    ('Dự báo mưa ở Đà Nẵng ngày mai?', 'out_of_scope'),
    ('Món bún bò nấu thế nào?', 'out_of_scope'),
]


def build_pack(records):
    by_article = {r['article']: r for r in records if r['source'] == 'phapdien'}
    result = {'pilot': [], 'heldout': []}
    for scope, items in [('business', BUSINESS), ('commerce', COMMERCE)]:
        for question, article, split in items:
            row = by_article[article]
            result[split].append({
                'question': question, 'relevant_ids': [row['id']],
                'expected_status': 'evidence_only', 'scope': scope,
                'article': article, 'source_url': row.get('source_url'),
                'reference_excerpt': row['content'][:1200],
                'reviewed': False, 'reviewer': None,
                'label_origin': 'AI draft grounded to corpus; not expert gold',
            })
    for split, items in [('pilot', NEGATIVE_PILOT), ('heldout', NEGATIVE_HELDOUT)]:
        for question, scope in items:
            precedent_number = re.search(r'\b\d+/\d{4}/AL\b', question)
            official = next((r for r in records if r.get('doc_type') == 'precedent'
                             and r.get('article') == precedent_number.group()
                             and r.get('metadata', {}).get('precedent_verification') == 'verified'
                             and r.get('metadata', {}).get('content_scope') == 'published_precedent_excerpt_only'), None) if precedent_number else None
            result[split].append({
                'question': question, 'relevant_ids': [],
                'expected_status': 'evidence_only' if official else 'no_evidence' if scope == 'precedent' else 'out_of_scope',
                'scope': scope, 'reviewed': False, 'reviewer': None,
                'label_origin': 'AI draft grounded to corpus; not expert gold',
                'review_note': ('Official precedent text absent from runtime corpus.' if scope == 'precedent' and not official else ''),
                **({'relevant_ids':[official['id']], 'source_url': official['source_url'],
                    'reference_excerpt': official['content']} if official else {}),
            })
    for split, rows in result.items():
        for i, row in enumerate(rows, 1): row['id'] = f'{split}-{i:02}'
    validate_splits(result)
    assert len(result['pilot']) == 30 and len(result['heldout']) == 15
    return result['pilot'], result['heldout']


if __name__ == '__main__':
    records=read_records('data/processed/records.jsonl')
    records += [json.loads(path.read_text(encoding='utf-8'))
                for path in sorted(Path('official').glob('*.json'))]
    pilot, heldout = build_pack(records)
    for name, rows in [('pilot_30_questions.v4.draft.jsonl', pilot),
                       ('heldout_15_questions.v3.draft.jsonl', heldout)]:
        target = Path('eval') / name
        if target.exists(): raise FileExistsError(f'Refusing to overwrite {target}')
        target.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
    print('30 pilot and 15 heldout AI drafts saved; neither is reviewed gold.')
