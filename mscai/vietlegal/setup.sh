#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
: "${1:?Usage: sh setup.sh /path/to/dataset-root}"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[test]'
cpu_needed=$(.venv/bin/python -c "import yaml; r=yaml.safe_load(open('config.yaml',encoding='utf-8'))['retrieval']; print(int(r['mode'] in ('cpu_dense','cpu_hybrid') or r.get('cpu_reranker',{}).get('enabled',False)))")
if [ "$cpu_needed" = 1 ]; then .venv/bin/python -m pip install -e '.[test,cpu-retrieval]'; fi
.venv/bin/python scripts/prepare_corpus.py --dataset-root "$1"
if [ "$cpu_needed" = 1 ]; then .venv/bin/python scripts/ensure_cpu_assets.py; fi
(cd ../src/ui && npm ci --no-audit --no-fund)
printf '%s\n' 'Run: .venv/bin/python scripts/run_local.py'
