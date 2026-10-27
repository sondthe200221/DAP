import json
from hashlib import sha256
import pyarrow as pa
import pyarrow.parquet as pq
from vietlegal.etl import run_etl,join_vectors
from tests.test_etl import law,vector


def test_streamed_import_matches_join_and_detects_conflicts_across_shards(tmp_path):
    dataset=tmp_path/'dataset'; legal=dataset/'phapdien-moj-gov-vn'; court=dataset/'anle-toaan-gov-vn'
    legal.mkdir(parents=True); court.mkdir()
    documents=[law(),law('s2'),law('s3')]
    embeddings=[vector(),vector('s2',0.12345678901234567),vector('s3')]
    later=[vector(value=0.5),vector('s2',0.12345678901234567)]
    pq.write_table(pa.Table.from_pylist(documents),legal/'documents-0.parquet')
    pq.write_table(pa.Table.from_pylist(embeddings),legal/'embeddings-0.parquet')
    pq.write_table(pa.Table.from_pylist(later),legal/'embeddings-1.parquet')
    court_documents=[{'doc_name':'court','markdown':'Quyết định dân sự.','category':'Civil','official_document_id':'1/DS'}]
    court_vectors=[{'doc_name':'court','embedding':[1.0]*4096,'embedding_dim':4096,
                    'embedding_model_id':embeddings[0]['embedding_model_id']}]
    pq.write_table(pa.Table.from_pylist(court_documents),court/'documents-0.parquet')
    pq.write_table(pa.Table.from_pylist(court_vectors),court/'embeddings-0.parquet')
    output=tmp_path/'output'; report=run_etl(dataset,output)
    baseline,rejected=join_vectors('phapdien',documents,embeddings+later)
    rows=[json.loads(line) for line in (output/'records.jsonl').read_text(encoding='utf8').splitlines()]
    assert {r['id'] for r in rows if r['source']=='phapdien'}=={r['id'] for r in baseline}
    assert report['phapdien']['rejected']==rejected
    stored=pq.read_table(output/'phapdien_filtered.parquet').to_pylist()
    assert stored[0]['embedding'][0]==0.12345678901234567
    assert len(rows)==3
    assert not list(output.glob('.*-candidates.parquet'))
    manifest=json.loads((output/'corpus_manifest.json').read_text())
    assert manifest['count']==3
    assert manifest['records_sha256']==sha256((output/'records.jsonl').read_bytes()).hexdigest()


def test_late_hash_metadata_takes_precedence_over_unhashed_vector(tmp_path):
    dataset=tmp_path/'dataset'; legal=dataset/'phapdien-moj-gov-vn'; court=dataset/'anle-toaan-gov-vn'
    legal.mkdir(parents=True); court.mkdir()
    document=law(); digest=sha256(document['content_text'].encode()).hexdigest()[:32]
    pq.write_table(pa.Table.from_pylist([document]),legal/'documents-0.parquet')
    pq.write_table(pa.Table.from_pylist([vector(value=0.5)]),legal/'embeddings-0.parquet')
    pq.write_table(pa.Table.from_pylist([{**vector(value=0.75),'embedding_text_hash':digest}]),legal/'embeddings-1.parquet')
    pq.write_table(pa.Table.from_pylist([{'doc_name':'court','markdown':'Văn bản dân sự.'}]),court/'documents-0.parquet')
    pq.write_table(pa.Table.from_pylist([{'doc_name':'court',**vector()}]),court/'embeddings-0.parquet')
    output=tmp_path/'output'; run_etl(dataset,output)
    assert pq.read_table(output/'phapdien_filtered.parquet').to_pylist()[0]['embedding'][0]==0.75
