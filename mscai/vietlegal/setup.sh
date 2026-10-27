#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
: "${1:?Usage: sh setup.sh /path/to/dataset-root}"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python scripts/prepare_corpus.py --dataset-root "$1"
(cd ../src/ui && npm ci --no-audit --no-fund)
printf '%s\n' 'Run: .venv/bin/python scripts/run_local.py'
