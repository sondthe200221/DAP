$ErrorActionPreference = 'Stop'
$runtimeRoot = Join-Path $PSScriptRoot 'mscai\vietlegal\data\runtime\ngrok-demo'
$statusFile = Join-Path $runtimeRoot 'status.json'
if (-not (Test-Path -LiteralPath $statusFile)) { Write-Host 'Chua co demo duoc khoi dong tu du an nay.'; exit 0 }
$demoState = Get-Content -LiteralPath $statusFile -Raw | ConvertFrom-Json
$demoProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($demoState.pid)"
if ($demoProcess) {
    $expectedPolicy = Join-Path $runtimeRoot 'policy.yml'
    if ($demoProcess.Name -notlike '*ngrok*' -or -not $demoProcess.CommandLine.Contains($expectedPolicy)) {
        throw 'Tien trinh khong khop voi demo cua du an; khong dung tien trinh nay.'
    }
    Stop-Process -Id $demoProcess.ProcessId
}
$demoState.state = 'stopped'
$demoState | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $statusFile -Encoding utf8
Write-Host 'Da dong link demo. Ung dung local va Ollama van duoc giu nguyen.'
