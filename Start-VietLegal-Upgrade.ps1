param([switch]$Initialize)
$ErrorActionPreference='Stop'
$root=Join-Path $PSScriptRoot 'mscai\vietlegal'
& (Join-Path $root 'scripts\start_databases.ps1') -Initialize:$Initialize
if ($LASTEXITCODE) { throw 'Database startup failed' }
$modelUrl='http://127.0.0.1:11435'
$privateFile=Join-Path $root 'data\runtime\private-config.json'
if (Test-Path -LiteralPath $privateFile) {
    $privateConfig=Get-Content -LiteralPath $privateFile -Raw | ConvertFrom-Json
    if ($privateConfig.VIETLEGAL_MODEL_URL) { $modelUrl=$privateConfig.VIETLEGAL_MODEL_URL }
}
if ($env:VIETLEGAL_MODEL_URL) { $modelUrl=$env:VIETLEGAL_MODEL_URL }
$modelUri=[Uri]$modelUrl
if ($modelUri.Host -in @('127.0.0.1','localhost')) {
$env:OLLAMA_HOST=$modelUri.Authority
try { $null=Invoke-RestMethod "$modelUrl/api/version" -TimeoutSec 2 }
catch {
    $ollama=(Get-Command ollama.exe -ErrorAction SilentlyContinue).Source
    if (-not $ollama) { $ollama=Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe' }
    Start-Process -FilePath $ollama -ArgumentList 'serve' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $root 'data\runtime\upgrade-ollama.log') -RedirectStandardError (Join-Path $root 'data\runtime\upgrade-ollama-error.log') | Out-Null
}
}
Push-Location $root
try { & (Join-Path $root '.venv\Scripts\python.exe') scripts/run_upgrade.py }
finally { Pop-Location }
