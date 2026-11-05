"""Build a source-only HF bundle using an explicit allowlist; never copies data/secrets."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]


def bundle_files():
    files = {p.name: p for p in (REPO/'deploy/hf-zerogpu').iterdir() if p.is_file()}
    # HF installs requirements.txt; use the resolved Linux pins, not drifting ranges.
    files['requirements.txt'] = REPO/'deploy/hf-zerogpu/requirements.lock'
    for p in (ROOT/'vietlegal').rglob('*.py'):
        if '__pycache__' not in p.parts:
            files['vietlegal/'+p.relative_to(ROOT/'vietlegal').as_posix()] = p
    for name in ('prepare_upgrade_assets.py', 'prepare_cpu_minilm.py', 'upload_worker.py'):
        files['scripts/'+name] = ROOT/'scripts'/name
    files['config.cloud-free.yaml'] = ROOT/'config.cloud-free.yaml'
    files['deploy-assets/bge-artifact.json'] = ROOT/'deploy-assets/bge-artifact.json'
    return files


def validate_metadata(text):
    import yaml
    parts=text.split('---',2)
    if len(parts)!=3:raise ValueError('Space README must contain YAML metadata')
    meta=yaml.safe_load(parts[1])
    colors={'red','yellow','green','blue','indigo','purple','pink','gray'}
    if meta.get('colorFrom') not in colors or meta.get('colorTo') not in colors:
        raise ValueError('Unsupported Hugging Face color metadata')
    if meta.get('sdk')!='gradio' or not isinstance(meta.get('python_version'),str):
        raise ValueError('Invalid Space SDK/Python metadata')
    return meta


def build(output):
    # A timestamp/name can be supplied; refuse to overwrite an existing package.
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError('Choose a new output filename; existing packages are preserved')
    files = bundle_files()
    validate_metadata(files['README.md'].read_text(encoding='utf-8'))
    manifest = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(files.items())}
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in sorted(files.items()):
            archive.writestr(name, path.read_bytes())
        archive.writestr('SOURCE_MANIFEST.json', json.dumps(manifest, indent=2)+'\n')
    with zipfile.ZipFile(output) as archive:
        for name, expected in manifest.items():
            if hashlib.sha256(archive.read(name)).hexdigest() != expected:
                raise ValueError('Package verification failed')
    result = {'package': str(output), 'source_files': len(files), 'bytes': output.stat().st_size,
              'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'private_data_included': False}
    print(json.dumps(result, indent=2))
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, default=ROOT/'data/runtime/cloud-bundle/VietLegal-HF-ZeroGPU.zip')
    build(p.parse_args().output)
