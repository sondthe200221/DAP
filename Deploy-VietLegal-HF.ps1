$ErrorActionPreference='Stop'
$root=Join-Path $PSScriptRoot 'mscai\vietlegal'
$name='VietLegal-HF-ZeroGPU-'+[Guid]::NewGuid().ToString('N')+'.zip'
$bundle=Join-Path $root (Join-Path 'data\runtime\cloud-bundle' $name)
& (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'scripts\build_free_cloud_bundle.py') --output $bundle
if ($LASTEXITCODE) { throw 'Goi ma chua qua kiem tra. Chua yeu cau token Write.' }
& (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'scripts\deploy_hf_space.py') --bundle $bundle --watch
if ($LASTEXITCODE) { throw 'Chua tai duoc Space. Chua thay doi goi phan cung.' }
