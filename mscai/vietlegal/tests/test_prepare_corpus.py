import hashlib
import json
import pytest
from scripts import prepare_corpus


def write_corpus(path, content=b'{"id":"a"}\n'):
    path.mkdir(parents=True, exist_ok=True)
    (path/'records.jsonl').write_bytes(content)
    (path/'corpus_manifest.json').write_text(json.dumps({
        'count':len(content.splitlines()), 'records_sha256':hashlib.sha256(content).hexdigest()}), encoding='utf-8')


def make_dataset(path):
    for source in ('phapdien-moj-gov-vn', 'anle-toaan-gov-vn'):
        folder=path/source; folder.mkdir(parents=True)
        for kind in ('documents','embeddings'): (folder/(kind+'-00000.parquet')).touch()


def test_existing_corpus_is_verified_and_not_rebuilt(tmp_path, monkeypatch):
    output=tmp_path/'processed'; write_corpus(output)
    monkeypatch.setattr(prepare_corpus,'run_etl',lambda *_: pytest.fail('Existing data must not be rebuilt'))
    assert prepare_corpus.prepare(tmp_path/'missing-dataset',output)==1
    assert (output/'records.jsonl').read_bytes()==b'{"id":"a"}\n'


def test_invalid_existing_corpus_is_not_overwritten(tmp_path):
    output=tmp_path/'processed'; write_corpus(output)
    (output/'records.jsonl').write_bytes(b'corrupt')
    with pytest.raises(ValueError,match='left untouched'): prepare_corpus.prepare(tmp_path,output)
    assert (output/'records.jsonl').read_bytes()==b'corrupt'


def test_failed_etl_does_not_publish_partial_corpus(tmp_path, monkeypatch):
    dataset=tmp_path/'dataset'; make_dataset(dataset)
    output=tmp_path/'data'/'processed'
    def fail(_,staging):
        (staging/'records.jsonl').write_text('partial',encoding='utf-8')
        raise OSError('interrupted')
    monkeypatch.setattr(prepare_corpus,'run_etl',fail)
    with pytest.raises(OSError,match='interrupted'): prepare_corpus.prepare(dataset,output)
    assert not output.exists()
    assert list(output.parent.iterdir())==[]


def test_verified_staging_is_published_as_complete_directory(tmp_path, monkeypatch):
    dataset=tmp_path/'dataset'; make_dataset(dataset)
    output=tmp_path/'data'/'processed'
    monkeypatch.setattr(prepare_corpus,'run_etl',lambda _, staging: write_corpus(staging))
    assert prepare_corpus.prepare(dataset,output)==1
    assert prepare_corpus.verify_corpus(output)==1
    assert list(output.parent.iterdir())==[output]
