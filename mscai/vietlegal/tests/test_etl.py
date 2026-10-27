import math
from hashlib import sha256

import pytest

from vietlegal.etl import canonical_record, select_document, join_vectors


def law(subject='s1', content='Nội dung điều luật'):
    return dict(subject_id=subject, article_id='Điều 13.1.LQ.1', topic_number=12,
                article_title='Điều 1', content_text=content, source_url='https://example.org')


def vector(subject='s1', value=1.0):
    return dict(subject_id=subject, article_id='Điều 13.1.LQ.1',
                embedding=[value]*4096, embedding_dim=4096,
                embedding_model_id='nvidia/Nemotron-3-Embed-8B-BF16')


def test_scope_and_empty_content():
    assert select_document('phapdien', law())
    assert not select_document('phapdien', {**law(), 'topic_number': 13})
    assert select_document('phapdien', {**law(), 'topic_number': 34})
    assert select_document('phapdien', {**law(), 'topic_number': 33})
    assert not select_document('phapdien', law(content='  '))
    assert select_document('anle', {'is_precedent': True, 'markdown': 'Án lệ'})
    assert select_document('anle', {'category': 'Commercial', 'markdown': 'Bản án'})
    assert not select_document('anle', {'category': 'Criminal', 'markdown': 'Bản án'})


def test_stable_id_preserves_distinct_provenance():
    a = canonical_record('phapdien', law())
    assert a['id'] == canonical_record('phapdien', law())['id']
    assert a['id'] != canonical_record('phapdien', law(subject='s2'))['id']
    assert a['id'] != canonical_record('phapdien', law(content='Sửa đổi'))['id']
    assert a['content'] == 'Nội dung điều luật'


def test_composite_join_does_not_mix_same_article_codes():
    rows, rejected = join_vectors('phapdien', [law(), law('s2')], [vector('s2', 0.5), vector()])
    assert not rejected
    assert [r['embedding'][0] for r in rows] == [1.0, 0.5]


@pytest.mark.parametrize('vectors,reason', [
    ([vector(), vector(value=0.5)], 'ambiguous_embedding'),
    ([], 'missing_embedding'),
    ([{**vector(), 'embedding': [1.0]}], 'invalid_embedding'),
    ([vector(value=math.nan)], 'invalid_embedding'),
    ([vector(value=0.0)], 'invalid_embedding'),
])
def test_bad_vectors_quarantined(vectors, reason):
    rows, rejected = join_vectors('phapdien', [law()], vectors)
    assert rows == []
    assert rejected[0]['reason'] == reason


def test_duplicate_identical_vectors_are_safe():
    rows, rejected = join_vectors('phapdien', [law()], [vector(), vector()])
    assert len(rows) == 1 and not rejected


def test_preserve_float64_precision():
    value = 0.12345678901234567
    rows, _ = join_vectors('phapdien', [law()], [vector(value=value)])
    assert rows[0]['embedding'][0] == value


def test_content_hash_resolves_colliding_article_vectors():
    digest = sha256(law()['content_text'].encode('utf-8')).hexdigest()[:32]
    rows, rejected = join_vectors('phapdien', [law()], [
        {**vector(value=0.5), 'embedding_text_hash': '0'*32},
        {**vector(), 'embedding_text_hash': digest},
    ])
    assert not rejected
    assert rows[0]['embedding'][0] == 1.0


def test_wrong_content_hash_is_rejected_even_with_unique_key():
    rows, rejected = join_vectors('phapdien', [law()], [
        {**vector(), 'embedding_text_hash': '0'*32},
    ])
    assert not rows
    assert rejected[0]['reason'] == 'embedding_text_mismatch'
