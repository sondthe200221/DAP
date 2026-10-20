"""Prepare an evidence packet; never mark inferred legal labels as verified."""
import argparse
import hashlib
import json
from pathlib import Path


def prepare(records, output):
    rows = [json.loads(line) for line in records.read_text(encoding='utf-8').splitlines()]
    flagged = [r for r in rows if r['doc_type'] == 'precedent']
    output.mkdir(parents=True, exist_ok=False)
    packet = []
    summary = ['# Hồ sơ thẩm định nhãn án lệ', '',
               'Các số án lệ dưới đây là nhãn từ dataset, chưa được xác nhận.',
               'Đối chiếu số quyết định, tòa án, ngày xét xử và nội dung với bản án lệ công bố chính thức; chỉ trùng số quyết định là chưa đủ.',
               'Không sửa trường reviewed khi chưa kiểm tra. Có thể ghi reject hoặc unresolved nếu nguồn không khớp/không truy cập được.', '',
               '| Tệp | Nhãn dataset | Quyết định nguồn |', '|---|---|---|']
    for i, row in enumerate(flagged, 1):
        name = f'case-{i:02}.md'
        meta = row.get('metadata', {})
        packet.append({'record_id': row['id'], 'dataset_precedent_number': row['article'],
                       'source_url': row.get('source_url'), 'content_sha256': hashlib.sha256(row['content'].encode()).hexdigest(),
                       'decision': 'unresolved', 'reviewed': False, 'reviewer': None,
                       'official_precedent_url': None, 'verified_precedent_number': None,
                       'court_matches': None, 'decision_number_matches': None,
                       'decision_date_matches': None, 'legal_issue_matches': None,
                       'review_notes': ''})
        body = f"# Hồ sơ {i:02}: nhãn dataset {row['article']}\n\n"
        body += f"Record ID: `{row['id']}`\n\nNguồn dataset: {row.get('source_url')}\n\n"
        body += '## Metadata gốc\n\n```json\n' + json.dumps({k:v for k,v in meta.items() if not k.startswith('embedding')}, ensure_ascii=False, indent=2) + '\n```\n\n'
        body += '## Toàn văn trong dataset (dữ liệu để đối chiếu)\n\n' + row['content'] + '\n'
        (output/name).write_text(body, encoding='utf-8')
        summary.append(f"| [{name}]({name}) | {row['article']} | {meta.get('official_document_id', '')} |")
    summary += ['', '## Cách trả kết quả', '',
                'Điền `decisions.json`: reviewer, decision (approve/reject/unresolved), URL bản án lệ chính thức và các trường đối chiếu. Giữ unresolved nếu chưa đủ căn cứ.',
                'Tệp này chỉ ghi nhận thẩm định, chưa tự động thay dữ liệu runtime. Bước nhập kết quả sẽ kiểm tra tính đầy đủ trước khi bật lại bản ghi.', '',
                f'SHA-256 corpus đầu vào: `{hashlib.sha256(records.read_bytes()).hexdigest()}`',
                f'Số bản ghi corpus: {len(rows)}; số hồ sơ cần đối chiếu: {len(flagged)}.']
    (output/'README.md').write_text('\n'.join(summary)+'\n', encoding='utf-8')
    (output/'decisions.json').write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Prepared {len(packet)} review cases in {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--records', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.records, args.output)
