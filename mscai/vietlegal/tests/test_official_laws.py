import json
from pathlib import Path
import pytest
from scripts.import_official_laws import split_articles, checked_url
from vietlegal.official import read_official_laws
from vietlegal.domains import domain_coverage

ROOT=Path(__file__).resolve().parents[1]


def test_pdf_spaced_article_numbers_and_signature_boundary():
    lines=[(f'Điều {n}. Nội dung {n}',n) for n in range(1,35)]
    lines += [('Điều 3 5. Điều kiện',35),('VĂN PHÒNG QUỐC HỘI',36),('Chữ ký',37)]
    articles=split_articles(lines)
    assert articles[-1]['number']=='35'
    assert articles[-1]['parts']==['Điều 3 5. Điều kiện']


def test_official_manifest_and_specialist_coverage():
    rows=read_official_laws(ROOT/'official/enterprise_laws.jsonl')
    keys={r['metadata']['enterprise_domain'] for r in rows}
    assert len(keys)==12
    assert all(a['available'] and a['status']=='partial' for a in domain_coverage(rows) if a['key'] in keys)
    real_estate=[r for r in rows if r['metadata']['enterprise_domain']=='real_estate']
    assert {r['article'] for r in real_estate}=={f'Điều {n}' for n in range(1,84)}


def test_tampered_official_source_fails_closed(tmp_path):
    original=ROOT/'official/enterprise_laws.jsonl'
    target=tmp_path/original.name
    target.write_bytes(original.read_bytes()+b'\n')
    target.with_suffix('.manifest.json').write_bytes(original.with_suffix('.manifest.json').read_bytes())
    with pytest.raises(ValueError,match='hash mismatch'): read_official_laws(target)
    with pytest.raises(ValueError): checked_url('https://example.com/law.pdf')
