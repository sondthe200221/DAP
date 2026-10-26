import json
from vietlegal.evaluation import validate_splits
from eval.prepare_eval_pack import build_pack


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
