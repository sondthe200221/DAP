param([switch]$Check)
$ErrorActionPreference = 'Stop'
$profileRoot = Join-Path $PSScriptRoot 'mscai\vietlegal'
$pythonExe = Join-Path $profileRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) { throw 'Can cai moi truong VietLegal truoc.' }
$mode = if ($Check) { '--check' } else { '--start' }
& $pythonExe (Join-Path $profileRoot 'scripts\ngrok_demo.py') $mode
if ($LASTEXITCODE -ne 0) { throw 'Chua mo duoc demo. Xem thong bao o tren.' }
