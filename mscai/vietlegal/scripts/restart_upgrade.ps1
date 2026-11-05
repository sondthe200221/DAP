$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$all=Get-CimInstance Win32_Process
$owners=@($all | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like "*$root*" -and $_.CommandLine -match 'scripts[\\/]run_upgrade.py' })
$ids=New-Object 'System.Collections.Generic.HashSet[int]'
foreach($p in $owners) { [void]$ids.Add([int]$p.ProcessId) }
do {
    $added=$false
    foreach($p in $all) {
        if ($ids.Contains([int]$p.ParentProcessId) -and $ids.Add([int]$p.ProcessId)) { $added=$true }
    }
} while($added)
foreach($p in $owners) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
foreach($id in $ids) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2
$p=Start-Process -FilePath (Join-Path $root '.venv\Scripts\python.exe') -ArgumentList 'scripts/run_upgrade.py' -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $root 'data\runtime\upgrade-launcher.log') -RedirectStandardError (Join-Path $root 'data\runtime\upgrade-launcher-error.log') -PassThru
Write-Output "Upgrade supervisor PID: $($p.Id)"
