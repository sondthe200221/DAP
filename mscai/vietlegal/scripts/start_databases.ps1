param([switch]$Initialize)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$services=Join-Path $root 'data\services'
$runtime=Join-Path $root 'data\runtime'
New-Item -ItemType Directory -Force -Path $runtime | Out-Null
$configFile=Join-Path $runtime 'private-config.json'
if (-not (Test-Path $configFile)) {
    $bytes=New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $secret=([BitConverter]::ToString($bytes)).Replace('-','').ToLower()
    $config=@{VIETLEGAL_DATABASE_URL="postgresql://vietlegal:${secret}@127.0.0.1:25433/vietlegal";VIETLEGAL_QDRANT_URL='http://127.0.0.1:6335';VIETLEGAL_OBJECT_ROOT=(Join-Path $root 'data\objects')}
    $config | ConvertTo-Json | Set-Content -LiteralPath $configFile -Encoding utf8
}
$config=Get-Content $configFile -Raw | ConvertFrom-Json
$dsn=[Uri]$config.VIETLEGAL_DATABASE_URL
if ($dsn.Host -ne '127.0.0.1') { throw 'This launcher only manages the isolated local databases.' }
$bin=Join-Path $services 'postgres\pgsql\bin'
$pgdata=Join-Path $services 'pgdata'
if (-not (Test-Path (Join-Path $pgdata 'PG_VERSION'))) {
    if (-not $Initialize) { throw 'Run once with -Initialize.' }
    $password=[Uri]::UnescapeDataString(($dsn.UserInfo -split ':',2)[1])
    $pwfile=Join-Path $runtime 'pg-init-password'
    [IO.File]::WriteAllText($pwfile,$password)
    try { & (Join-Path $bin 'initdb.exe') -D $pgdata -U vietlegal --pwfile=$pwfile --auth=scram-sha-256 --encoding=UTF8 --locale=C; if ($LASTEXITCODE) { throw 'initdb failed' } }
    finally { Remove-Item -LiteralPath $pwfile -ErrorAction SilentlyContinue }
}
& (Join-Path $bin 'pg_ctl.exe') status -D $pgdata *> $null
if ($LASTEXITCODE -ne 0) {
    & (Join-Path $bin 'pg_ctl.exe') start -D $pgdata -l (Join-Path $runtime 'postgres.log') -o '-p 25433 -h 127.0.0.1'
    if ($LASTEXITCODE) { throw 'PostgreSQL failed to start' }
}
$env:PGPASSWORD=[Uri]::UnescapeDataString(($dsn.UserInfo -split ':',2)[1])
try {
    $exists=& (Join-Path $bin 'psql.exe') -h 127.0.0.1 -p 25433 -U vietlegal -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='vietlegal'"
    if ($exists -ne '1') { & (Join-Path $bin 'createdb.exe') -h 127.0.0.1 -p 25433 -U vietlegal vietlegal }
} finally { Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue }
$qconfig=Join-Path $services 'qdrant.yaml'
$storage=(Join-Path $services 'qdrant-storage').Replace('\','/')
@"
storage:
  storage_path: '$storage'
  snapshots_path: '$storage/snapshots'
service:
  host: 127.0.0.1
  http_port: 6335
  grpc_port: 6336
telemetry_disabled: true
"@ | Set-Content -LiteralPath $qconfig -Encoding utf8
try { $null=Invoke-RestMethod http://127.0.0.1:6335/healthz -TimeoutSec 2 }
catch {
    Start-Process -FilePath (Join-Path $services 'qdrant\qdrant.exe') -ArgumentList '--config-path',"`"$qconfig`"" -WorkingDirectory $services -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runtime 'qdrant.log') -RedirectStandardError (Join-Path $runtime 'qdrant-error.log') | Out-Null
}
Write-Output 'Isolated PostgreSQL: 25433; Qdrant: 6335. Secrets are stored in ignored data/runtime.'
