param([string]$DatasetRoot = 'F:\DAP')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
uv venv --python 3.12 .venv
if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --extra test
if ($LASTEXITCODE -ne 0) { throw 'dependencies failed' }
& .venv/Scripts/python.exe scripts/etl_vietlegal.py --dataset-root $DatasetRoot
if ($LASTEXITCODE -ne 0) { throw 'ETL failed' }
$uiDirectory = Join-Path $PSScriptRoot '..\src\ui'
Push-Location $uiDirectory
try {
    npm.cmd ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'UI dependency installation failed' }
} finally { Pop-Location }
Write-Host 'Ready. Run Start-VietLegal.ps1 in the repository root (or double-click Start-VietLegal.cmd).'
