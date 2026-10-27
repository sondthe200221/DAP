"""Create an initial corpus without modifying an existing one."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vietlegal.etl import run_etl


def verify_corpus(directory):
    records, manifest = directory / 'records.jsonl', directory / 'corpus_manifest.json'
    if not records.is_file() or not manifest.is_file():
        raise ValueError(f'Existing corpus is incomplete: {directory}. It was left untouched.')
    metadata = json.loads(manifest.read_text(encoding='utf-8'))
    digest = hashlib.sha256()
    count = 0
    with records.open('rb') as stream:
        for line in stream:
            digest.update(line)
            if line.strip(): count += 1
    if digest.hexdigest() != metadata.get('records_sha256') or count != metadata.get('count'):
        raise ValueError(f'Existing corpus hash or record count does not match its manifest: {directory}. It was left untouched.')
    return count


def prepare(dataset_root, output):
    output = output.resolve()
    if output.exists():
        count = verify_corpus(output)
        print(f'Using existing verified corpus: {count} records in {output}', flush=True)
        return count
    dataset_root = dataset_root.resolve()
    for folder in ('phapdien-moj-gov-vn', 'anle-toaan-gov-vn'):
        root = dataset_root / folder
        for kind in ('documents', 'embeddings'):
            if not any(root.glob(f'{kind}-*.parquet')):
                raise FileNotFoundError(f'Missing {kind} dataset shards in {root}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.vietlegal-etl-', dir=output.parent) as temp:
        staging = Path(temp).resolve()
        if not staging.is_relative_to(output.parent.resolve()):
            raise ValueError('Temporary ETL directory is outside the output parent')
        run_etl(dataset_root, staging)
        count = verify_corpus(staging)
        # Windows refuses to replace an existing directory. On other systems,
        # checking first also avoids intentionally replacing another corpus.
        if output.exists(): raise FileExistsError(f'Corpus appeared during preparation: {output}')
        os.rename(staging, output)
    print(f'Created verified corpus: {count} records in {output}', flush=True)
    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-root', required=True, type=Path)
    parser.add_argument('--output', type=Path, default=Path('data/processed'))
    args = parser.parse_args()
    try:
        prepare(args.dataset_root, args.output)
    except (ValueError, OSError, json.JSONDecodeError) as error:
        print(f'Corpus preparation failed: {error}', file=sys.stderr)
        sys.exit(1)
