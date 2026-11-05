$ErrorActionPreference='Stop'
$root=Join-Path $PSScriptRoot 'mscai\vietlegal'
& (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'scripts\configure_cloud_free.py')
if ($LASTEXITCODE) { throw 'Chua luu duoc cau hinh cloud. Hay kiem tra thong bao.' }
