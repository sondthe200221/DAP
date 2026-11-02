$ErrorActionPreference = 'Stop'
$profileRoot = Join-Path $PSScriptRoot 'mscai\vietlegal'
$pythonExe = Join-Path $profileRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) { throw 'Can cai moi truong VietLegal truoc.' }
Write-Host 'Mo https://dashboard.ngrok.com/get-started/your-authtoken, dang nhap va sao chep Authtoken.'
Write-Host 'Ma se duoc nhap an tren may; khong can gui vao chat.'
& $pythonExe (Join-Path $profileRoot 'scripts\ngrok_demo.py') --configure-auth
if ($LASTEXITCODE -ne 0) { throw 'Chua cau hinh duoc ma ket noi ngrok.' }
