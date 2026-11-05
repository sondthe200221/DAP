"""Pinned bootstrap; no remote install script, shell expansion or private data bundle."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time
import urllib.request
import zstandard

OLLAMA_URL = 'https://github.com/ollama/ollama/releases/download/v0.34.2/ollama-linux-amd64.tar.zst'
OLLAMA_SHA256 = 'e155b83589986d2c581fdbf1381ea3ebdb16549883679cd5a0627f7cdc05b12b'
BGE_NAME = 'bge-m3:567m'
BGE_DIGEST = '7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def prepare_assets(root):
    (root/'reports').mkdir(exist_ok=True)
    for script in ('prepare_upgrade_assets.py', 'prepare_cpu_minilm.py'):
        subprocess.run([sys.executable, str(root/'scripts'/script)], cwd=root, check=True)


def start_bge(root):
    cache = root/'data/services/ollama-linux'
    executable = cache/'bin/ollama'
    if not executable.exists():
        cache.mkdir(parents=True, exist_ok=True)
        archive = cache/'ollama.tar.zst'
        urllib.request.urlretrieve(OLLAMA_URL, archive)
        if digest(archive) != OLLAMA_SHA256:
            raise ValueError('Ollama Linux distribution hash mismatch')
        with archive.open('rb') as stream:
            with zstandard.ZstdDecompressor().stream_reader(stream) as decoded:
                with tarfile.open(fileobj=decoded, mode='r|') as tar:
                    tar.extractall(cache, filter='data')
        archive.unlink()
    env = {**os.environ, 'OLLAMA_HOST': '127.0.0.1:11434', 'OLLAMA_NO_CLOUD': 'true',
           'OLLAMA_MODELS': str(root/'data/ollama-models'), 'OLLAMA_NUM_PARALLEL': '1',
           'CUDA_VISIBLE_DEVICES': '-1', 'OLLAMA_MAX_LOADED_MODELS': '1'}
    process = subprocess.Popen([str(executable), 'serve'], env=env)
    try:
        for _ in range(90):
            try:
                urllib.request.urlopen('http://127.0.0.1:11434/api/version', timeout=3).close()
                break
            except OSError:
                if process.poll() is not None:
                    raise RuntimeError('BGE service exited')
                time.sleep(1)
        else:
            raise RuntimeError('BGE service did not start')
        subprocess.run([str(executable), 'pull', BGE_NAME], env=env, check=True, timeout=1800)
        with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=10) as response:
            tags = json.load(response)['models']
        if not any(m['name'] == BGE_NAME and m['digest'] == BGE_DIGEST for m in tags):
            raise ValueError('BGE digest does not match the reused vector index')
    except BaseException:
        process.terminate()
        raise
    return process
