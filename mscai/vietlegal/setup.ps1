param([string]$DatasetRoot = 'F:\DAP', [string]$Python = '')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    if (-not $Python) {
        $workspaceRoot = Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent
        $existingPython = Join-Path $workspaceRoot '.venv-vietlegal\Scripts\python.exe'
        $Python = if (Test-Path -LiteralPath $existingPython) { $existingPython } else { '3.12' }
    }
    uv venv --python $Python .venv
    if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
}
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --extra test
if ($LASTEXITCODE -ne 0) { throw 'dependencies failed' }
& .venv/Scripts/python.exe scripts/prepare_corpus.py --dataset-root $DatasetRoot
if ($LASTEXITCODE -ne 0) { throw 'ETL failed' }
$uiDirectory = Join-Path $PSScriptRoot '..\src\ui'
Push-Location $uiDirectory
try {
    npm.cmd ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'UI dependency installation failed' }
} finally { Pop-Location }
Write-Host 'Ready. Run Start-VietLegal.ps1 in the repository root (or double-click Start-VietLegal.cmd).'
