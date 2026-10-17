param([string]$DatasetRoot = 'F:\DAP')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
uv venv --python 3.12 .venv
if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --extra test
if ($LASTEXITCODE -ne 0) { throw 'dependencies failed' }
& .venv/Scripts/python.exe scripts/etl_vietlegal.py --dataset-root $DatasetRoot
if ($LASTEXITCODE -ne 0) { throw 'ETL failed' }
Write-Host 'Start: .venv/Scripts/python.exe -m uvicorn vietlegal.api:app --host 127.0.0.1 --port 8023'
