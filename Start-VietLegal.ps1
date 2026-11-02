param([switch]$Dev, [switch]$Check, [switch]$NoBrowser, [switch]$Cpu, [int]$BackendPort=8023, [int]$UiPort=5173, [string]$Config='')
$ErrorActionPreference = 'Stop'
$profileRoot = Join-Path $PSScriptRoot 'mscai\vietlegal'
$pythonCandidates = @(
    (Join-Path $profileRoot '.venv\Scripts\python.exe'),
    (Join-Path (Split-Path $PSScriptRoot -Parent) '.venv-vietlegal\Scripts\python.exe')
)
$pythonExe = $pythonCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $pythonExe) { throw 'Python environment missing. Run mscai\vietlegal\setup.ps1 first.' }
$launchArgs = @((Join-Path $profileRoot 'scripts\run_local.py'), '--backend-port', "$BackendPort", '--ui-port', "$UiPort")
if ($Dev) { $launchArgs += '--dev' }
if ($Check) { $launchArgs += '--check' }
if ($NoBrowser) { $launchArgs += '--no-browser' }
if ($Cpu -and $Config) { throw 'Choose -Cpu or -Config, not both.' }
if ($Cpu) { $launchArgs += '--cpu' }
if ($Config) { $launchArgs += @('--config', (Resolve-Path -LiteralPath $Config).Path) }
& $pythonExe @launchArgs
if ($LASTEXITCODE -ne 0) { throw 'VietLegal could not start. See the error above.' }
