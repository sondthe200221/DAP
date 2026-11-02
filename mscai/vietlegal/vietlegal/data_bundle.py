"""Portable CPU data releases: hash verification, non-overwriting restore and diff.

Bundles contain data/configuration only, never model weights, secrets or user history.
Internal hashes detect corruption, not authenticity or legal validity.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
import zipfile
import yaml

SCHEMA = 'vietlegal-cpu-data-v1'
CHUNK = 1024 * 1024


def file_hash(path):
    digest = sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(CHUNK), b''):
            digest.update(block)
    return digest.hexdigest()


def cpu_config(config):
    cfg = json.loads(json.dumps(config))
    cfg['retrieval']['mode'] = 'bm25'
    cfg['retrieval'].setdefault('cpu_reranker', {})['enabled'] = False
    cfg['generation']['mode'] = 'extractive'
    for key in ('classifier', 'reranker', 'nli'):
        cfg.setdefault(key, {})['enabled'] = False
    return cfg


def data_files(config_path):
    config_path = Path(config_path).resolve()
    root = config_path.parent
    cfg = cpu_config(yaml.safe_load(config_path.read_text(encoding='utf-8')))
    paths = set()
    def include(value):
        path = (root / value).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f'Data file missing or outside configuration directory: {value}')
        paths.add(path)
        for companion in (path.with_suffix('.manifest.json'), path.with_suffix('.sha256')):
            if companion.is_file():
                paths.add(companion)
        return path.relative_to(root).as_posix()
    for key, value in cfg['data'].items():
        cfg['data'][key] = [include(v) for v in value] if isinstance(value, list) else include(value)
    return cfg, {p.relative_to(root).as_posix(): p for p in paths}


def check_corpus(stream, expected):
    digest = sha256(); ids = set(); count = 0
    for line in stream:
        digest.update(line)
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row.get('id'), str) or row['id'] in ids or not isinstance(row.get('content'), str):
            raise ValueError('Duplicate/invalid corpus record')
        ids.add(row['id']); count += 1
    if digest.hexdigest() != expected['records_sha256'] or count != expected['count']:
        raise ValueError('Corpus does not match its pinned manifest')
    return count


def backup(config_path, output):
    config_path, output = Path(config_path).resolve(), Path(output).resolve()
    cfg, sources = data_files(config_path)
    manifest = json.loads(sources[cfg['data']['manifest']].read_text(encoding='utf-8'))
    with sources[cfg['data']['records']].open('rb') as stream:
        count = check_corpus(stream, manifest)
    sidecar = output.with_suffix(output.suffix + '.sha256')
    if output.exists() or sidecar.exists():
        raise FileExistsError('Choose a new backup path; existing releases are preserved')
    output.parent.mkdir(parents=True, exist_ok=True)
    config_raw = yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False).encode()
    info = {'schema': SCHEMA, 'created_at': datetime.now(timezone.utc).isoformat(),
            'base_corpus_records': count, 'config': 'config.cpu.yaml',
            'source_config_sha256': file_hash(config_path), 'files': {},
            'legal_completeness_verified': False}
    with output.open('xb') as archive:
        try:
            with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
                for name, source in sorted(sources.items()):
                    digest = sha256(); size = 0
                    with source.open('rb') as stream, bundle.open(name, 'w', force_zip64=True) as target:
                        for block in iter(lambda: stream.read(CHUNK), b''):
                            target.write(block); digest.update(block); size += len(block)
                    info['files'][name] = {'sha256': digest.hexdigest(), 'bytes': size}
                bundle.writestr('config.cpu.yaml', config_raw)
                info['files']['config.cpu.yaml'] = {'sha256': sha256(config_raw).hexdigest(), 'bytes': len(config_raw)}
                bundle.writestr('bundle-manifest.json', json.dumps(info, ensure_ascii=False, indent=2).encode())
        except BaseException:
            archive.close(); output.unlink(missing_ok=True)
            raise
    try:
        verify(output)
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    digest = file_hash(output)
    with sidecar.open('x', encoding='utf-8') as stream:
        stream.write(digest + '\n')
    return {'archive': str(output), 'sha256': digest, 'files': len(info['files']),
            'base_corpus_records': count, 'bytes': output.stat().st_size}


def safe_name(name):
    if '\\' in name or ':' in name or name.startswith('/') or any(p in {'', '.', '..'} for p in name.split('/')):
        raise ValueError('Unsafe archive path')
    reserved = {'con','prn','aux','nul',*[f'com{i}' for i in range(1,10)],*[f'lpt{i}' for i in range(1,10)]}
    if any(p.rstrip('. ') != p or p.split('.')[0].casefold() in reserved for p in name.split('/')):
        raise ValueError('Unsafe Windows archive path')
    return PurePosixPath(name)


def verify(archive, expected_sha256=None):
    archive = Path(archive)
    if expected_sha256 and file_hash(archive) != expected_sha256:
        raise ValueError('Archive SHA256 differs from the expected external hash')
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        names = [e.filename for e in entries]
        if len(entries) > 500 or len(set(n.casefold() for n in names)) != len(names):
            raise ValueError('Too many or duplicate archive entries')
        if sum(e.file_size for e in entries) > 8 * 1024**3:
            raise ValueError('Archive exceeds the 8 GiB uncompressed limit')
        for entry in entries:
            safe_name(entry.filename)
            if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError('Only regular data files are accepted')
        if 'bundle-manifest.json' not in names or bundle.getinfo('bundle-manifest.json').file_size > 1024**2:
            raise ValueError('Missing or oversized bundle manifest')
        info = json.loads(bundle.read('bundle-manifest.json'))
        if info.get('schema') != SCHEMA or set(names) != set(info['files']) | {'bundle-manifest.json'}:
            raise ValueError('Unrecognized or incomplete bundle')
        for name, expected in info['files'].items():
            digest = sha256(); size = 0
            with bundle.open(name) as stream:
                for block in iter(lambda: stream.read(CHUNK), b''):
                    digest.update(block); size += len(block)
            if digest.hexdigest() != expected['sha256'] or size != expected['bytes']:
                raise ValueError(f'Corrupt bundle file: {name}')
        config = yaml.safe_load(bundle.read(info['config']))
        if config != cpu_config(config):
            raise ValueError('Restore configuration must disable neural models')
        for value in config['data'].values():
            for name in value if isinstance(value, list) else [value]:
                safe_name(name)
                if name not in info['files']:
                    raise ValueError('Configuration references an unbundled file')
        corpus_manifest = json.loads(bundle.read(config['data']['manifest']))
        with bundle.open(config['data']['records']) as stream:
            count = check_corpus(stream, corpus_manifest)
        if count != info['base_corpus_records']:
            raise ValueError('Bundle count mismatch')
    return info


def restore(archive, destination, expected_sha256=None):
    archive, destination = Path(archive).resolve(), Path(destination).resolve()
    info = verify(archive, expected_sha256)
    if destination.exists():
        raise FileExistsError('Restore only into a new directory; live data is never overwritten')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.vietlegal-restore-', dir=destination.parent) as temporary:
        staging = Path(temporary).resolve()
        if not staging.is_relative_to(destination.parent):
            raise ValueError('Restore staging escaped destination parent')
        with zipfile.ZipFile(archive) as bundle:
            for name, expected in info['files'].items():
                path = staging / safe_name(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                digest = sha256(); size = 0
                with bundle.open(name) as source, path.open('xb') as target:
                    for block in iter(lambda: source.read(CHUNK), b''):
                        target.write(block); digest.update(block); size += len(block)
                if digest.hexdigest() != expected['sha256'] or size != expected['bytes']:
                    raise ValueError('Archive changed while restoring; no release was published')
        (staging/'bundle-manifest.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
        os.rename(staging, destination)
    return {'restored_to': str(destination), 'config': str(destination / info['config']),
            'files_verified': len(info['files']), 'base_corpus_records': info['base_corpus_records'],
            'activated': False}


def compare(current, candidate):
    old, new = verify(current), verify(candidate)
    def inventory(path, info):
        with zipfile.ZipFile(path) as bundle:
            config = yaml.safe_load(bundle.read(info['config']))
            with bundle.open(config['data']['records']) as stream:
                return {r['id']: sha256(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                        for line in stream if line.strip() for r in [json.loads(line)]}
    before, after = inventory(current, old), inventory(candidate, new)
    added, removed = sorted(after.keys()-before.keys()), sorted(before.keys()-after.keys())
    changed = sorted(k for k in before.keys() & after.keys() if before[k] != after[k])
    artifacts = sorted(k for k in old['files'].keys() | new['files'].keys() if old['files'].get(k) != new['files'].get(k))
    return {'added': len(added), 'removed': len(removed), 'changed': len(changed),
            'added_ids_sample': added[:200], 'removed_ids_sample': removed[:200], 'changed_ids_sample': changed[:200],
            'changed_artifacts': artifacts, 'requires_review': bool(added or removed or changed or artifacts),
            'automatically_activated': False, 'legal_validity_verified': False}
