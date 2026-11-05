$ErrorActionPreference='Stop'
$root=Join-Path $PSScriptRoot 'mscai\vietlegal'
$all=Get-CimInstance Win32_Process
$owners=@($all | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like "*$root*" -and $_.CommandLine -match 'scripts[\\/]run_upgrade.py' })
$ownedIds=New-Object 'System.Collections.Generic.HashSet[int]'
foreach($process in $owners){[void]$ownedIds.Add([int]$process.ProcessId)}
do {
 $added=$false
 foreach($process in $all){if($ownedIds.Contains([int]$process.ParentProcessId) -and $ownedIds.Add([int]$process.ProcessId)){$added=$true}}
}while($added)
foreach($process in $owners){Stop-Process -Id $process.ProcessId -Force -ErrorAction SilentlyContinue}
foreach($ownedId in $ownedIds){Stop-Process -Id $ownedId -Force -ErrorAction SilentlyContinue}
Write-Output 'Da dung API/UI/worker cua ban nang cap. Ban goc, ngrok, Ollama va database duoc giu nguyen.'
