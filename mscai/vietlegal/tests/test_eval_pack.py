import json
from vietlegal.evaluation import validate_splits
from eval.prepare_eval_pack import BUSINESS, COMMERCE, build_pack


def test_pack_has_distinct_questions_and_no_false_precedent_gold():
    def law(article):
        return {'id': article, 'article': article, 'source': 'phapdien',
                'doc_type': 'law', 'content': 'Văn bản pháp luật về ' + article,
                'source_url': 'https://phapdien.moj.gov.vn', 'metadata': {}}
    records = [law(article) for _, article, _ in
               build_pack.__globals__['BUSINESS'] + build_pack.__globals__['COMMERCE']]
    pilot, heldout = build_pack(records)
    assert len(pilot) == 30 and len(heldout) == 15
    validate_splits({'pilot': pilot, 'heldout': heldout})
    for row in pilot + heldout:
        assert row['reviewed'] is False
        assert row['label_origin'] == 'AI draft grounded to corpus; not expert gold'
        if '44/2021/AL' in row['question'] or '67/2023/AL' in row['question']:
            assert row['relevant_ids'] == []
            assert row['expected_status'] == 'no_evidence'
        elif row['relevant_ids']:
            assert len(row['relevant_ids']) == 1
            assert row['source_url'] == 'https://phapdien.moj.gov.vn'


def test_pack_uses_only_verified_official_precedent_excerpts():
    def law(article):
        return {'id': article, 'article': article, 'source': 'phapdien',
                'doc_type': 'law', 'content': article, 'source_url': 'https://phapdien.moj.gov.vn'}
    records = [law(article) for _, article, _ in
               BUSINESS + COMMERCE]
    for number in ('44/2021/AL', '67/2023/AL'):
            records.append({'id': 'official-' + number, 'source': 'official_court', 'article': number,
                        'doc_type': 'precedent', 'content': 'Official excerpt',
                        'source_url': 'https://anle.toaan.gov.vn',
                        'metadata': {'precedent_verification': 'verified',
                                     'content_scope': 'published_precedent_excerpt_only'}})
    pilot, heldout = build_pack(records)
    for row in pilot + heldout:
        if '44/2021/AL' in row['question'] or '67/2023/AL' in row['question']:
            number = '44/2021/AL' if '44/2021/AL' in row['question'] else '67/2023/AL'
            assert row['relevant_ids'] == ['official-' + number]
            assert row['expected_status'] == 'evidence_only'
