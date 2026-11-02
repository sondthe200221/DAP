param([string]$DatasetRoot = 'F:\DAP', [string]$Python = '', [switch]$Cpu)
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
$configFile = if ($Cpu) { 'config.bm25.yaml' } else { 'config.yaml' }
$cpuNeeded = & .venv/Scripts/python.exe -c "import yaml; r=yaml.safe_load(open('$configFile',encoding='utf-8'))['retrieval']; print(int(r['mode'] in ('cpu_dense','cpu_hybrid') or r.get('cpu_reranker',{}).get('enabled',False)))"
if ($cpuNeeded -eq '1') {
    uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --extra test --extra cpu-retrieval
    if ($LASTEXITCODE -ne 0) { throw 'CPU retrieval dependencies failed' }
}
$nliNeeded = & .venv/Scripts/python.exe -c "import yaml; n=yaml.safe_load(open('$configFile',encoding='utf-8')).get('nli',{}); print(int(n.get('enabled',False) and n.get('backend')=='onnx_cpu'))"
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect NLI profile' }
if ($nliNeeded -eq '1') {
    uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --extra test --extra cpu-nli
    if ($LASTEXITCODE -ne 0) { throw 'CPU NLI dependencies failed' }
    & .venv/Scripts/python.exe scripts/prepare_nli_assets.py --config $configFile
    if ($LASTEXITCODE -ne 0) { throw 'NLI asset verification failed; existing files were preserved' }
}
& .venv/Scripts/python.exe scripts/prepare_corpus.py --dataset-root $DatasetRoot
if ($LASTEXITCODE -ne 0) { throw 'ETL failed' }
if ($cpuNeeded -eq '1') {
    & .venv/Scripts/python.exe scripts/ensure_cpu_assets.py
    if ($LASTEXITCODE -ne 0) { throw 'CPU assets failed verification; existing index was preserved. See error above.' }
}
$uiDirectory = Join-Path $PSScriptRoot '..\src\ui'
Push-Location $uiDirectory
try {
    npm.cmd ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'UI dependency installation failed' }
} finally { Pop-Location }
Write-Host 'Ready. Run Start-VietLegal.ps1 in the repository root (or double-click Start-VietLegal.cmd).'
if ($Cpu) { Write-Host 'CPU-only: Start-VietLegal.ps1 -Cpu. No BGE, Qwen or PhoBERT models required.' }
