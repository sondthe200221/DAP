"""Download a pinned, already-trained multilingual NLI model; no training."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import httpx

ROOT = Path(__file__).resolve().parents[1]
MODEL_ID = 'MoritzLaurer/mDeBERTa-v3-base-mnli-xnli'
REVISION = '8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c'
FILES = {'config.json': None,
         'tokenizer.json': '3aca3ce69a0a35aeb144a52c4f1d41c4246b8785f8f398315cc8fb6b24057810',
         'onnx/model_quantized.onnx': '27c39e884c14b03cf46cfc5485971b6db70ff330220d93dfe729c63fde43af0e'}
FP32_FILE='onnx/model.onnx'
FP32_SHA256='7d39629484bdad052176a0cff26ffe408d8c2b69c7abd242716fee320badd661'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def prepare(output,precision='int8'):
    output.mkdir(parents=True, exist_ok=True)
    files=dict(FILES)
    if precision=='fp32':
        files.pop('onnx/model_quantized.onnx')
        files[FP32_FILE]=FP32_SHA256
    with httpx.Client(trust_env=False, follow_redirects=True, timeout=180) as client:
        response = client.get(f'https://huggingface.co/api/models/{MODEL_ID}/revision/{REVISION}', params={'blobs': 'true'})
        response.raise_for_status()
        metadata = response.json()
        if metadata['sha'] != REVISION:
            raise ValueError('NLI revision changed')
        remote = {r['rfilename']: r for r in metadata['siblings']}
        for name, expected in files.items():
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if expected and remote[name].get('lfs', {}).get('sha256') != expected:
                raise ValueError('NLI upstream artifact changed')
            if not path.exists():
                temporary = path.with_suffix(path.suffix + '.part')
                with client.stream('GET', f'https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{name}') as download:
                    download.raise_for_status()
                    with temporary.open('wb') as f:
                        for block in download.iter_bytes(chunk_size=1024 * 1024):
                            f.write(block)
                if expected and digest(temporary) != expected:
                    raise ValueError(f'Hash mismatch: {name}')
                temporary.replace(path)
            if expected and digest(path) != expected:
                raise ValueError(f'Local NLI file changed: {name}')
            if not expected:
                raw = path.read_bytes()
                blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
                if blob != remote[name]['blobId']:
                    raise ValueError(f'Git blob mismatch: {name}')
            print(f'Verified {name}: {path.stat().st_size} bytes', flush=True)
    labels = json.loads((output / 'config.json').read_text(encoding='utf-8'))['id2label']
    if set(labels.values()) != {'entailment', 'neutral', 'contradiction'}:
        raise ValueError('Unexpected NLI label mapping')
    manifest = {'model_id': MODEL_ID, 'revision': REVISION, 'model_file': FP32_FILE if precision=='fp32' else 'onnx/model_quantized.onnx',
                'backend': 'onnxruntime_cpu', 'training_performed': False,
                'legal_domain_finetuned': False, 'id2label': labels,
                'files': [{'name': name, 'sha256': digest(output / name)} for name in files]}
    target = output / 'artifact_manifest.json'
    value = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
    if target.exists() and target.read_text(encoding='utf-8') != value:
        raise ValueError('Existing NLI manifest differs; choose a new directory')
    target.write_text(value, encoding='utf-8')
    print(json.dumps({'manifest': str(target), 'artifact_sha256': digest(target)}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    location=parser.add_mutually_exclusive_group()
    location.add_argument('--output', type=Path)
    location.add_argument('--config',type=Path)
    parser.add_argument('--precision',choices=['int8','fp32'])
    args = parser.parse_args()
    if args.config:
        import yaml
        config_path=args.config.resolve()
        config=yaml.safe_load(config_path.read_text(encoding='utf-8')).get('nli',{})
        if not config.get('enabled') or config.get('backend')!='onnx_cpu':
            print('CPU NLI disabled for this profile.');sys.exit(0)
        output=(config_path.parent/config['model_path']).resolve()
        manifest_path=output/'artifact_manifest.json'
        if not manifest_path.exists():
            prepare(output,args.precision or config.get('precision','fp32'))
        if digest(manifest_path)!=config.get('artifact_sha256'):
            raise ValueError('Prepared NLI manifest does not match the config; existing files were preserved')
        manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
        for entry in manifest['files']:
            path=(output/entry['name']).resolve()
            if not path.is_relative_to(output) or digest(path)!=entry['sha256']:
                raise ValueError('NLI artifact hash mismatch; existing files were preserved')
        print('CPU NLI verified against the configured manifest; no training or index rebuild.')
    else:
        prepare((args.output or ROOT/'models/cpu_nli').resolve(),args.precision or 'int8')
