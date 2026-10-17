#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
: "${1:?Usage: sh setup.sh /path/to/dataset-root}"
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python scripts/etl_vietlegal.py --dataset-root "$1"
printf '%s\n' 'Run: .venv/bin/python -m uvicorn vietlegal.api:app --host 127.0.0.1 --port 8023'
