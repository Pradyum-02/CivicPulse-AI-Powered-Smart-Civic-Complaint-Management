$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$State = Join-Path $Root '.runtime/servers.json'
$LocalEnv = Join-Path $Root '.runtime/local.env'
if (Test-Path -LiteralPath $State) {
    $Saved = Get-Content -Raw -LiteralPath $State | ConvertFrom-Json
    foreach ($Side in 'Frontend', 'Backend') {
        $Process = Get-Process -Id $Saved.("${Side}Id") -ErrorAction SilentlyContinue
        if ($Process -and $Process.StartTime.ToUniversalTime().Ticks.ToString() -eq $Saved.("${Side}Started")) {
            & taskkill.exe /PID $Process.Id /T /F | Out-Null
            if ($LASTEXITCODE -ne 0 -and (Get-Process -Id $Process.Id -ErrorAction SilentlyContinue)) {
                throw "The CivicPulse $Side process could not be stopped."
            }
        }
    }
    if ($Saved.Local -and (Test-Path -LiteralPath $LocalEnv)) {
        & (Join-Path $Root '.venv/Scripts/python.exe') (Join-Path $Root 'scripts/local_postgres.py') stop
        if ($LASTEXITCODE -ne 0) { throw 'The CivicPulse PostgreSQL cluster could not be stopped.' }
    }
    Remove-Item -LiteralPath $State
}
Write-Host 'CivicPulse is stopped.'
