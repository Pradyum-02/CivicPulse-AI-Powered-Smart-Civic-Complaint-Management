param([switch]$Local, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Runtime = Join-Path $Root '.runtime'
$State = Join-Path $Runtime 'servers.json'
$Python = Join-Path $Root '.venv/Scripts/python.exe'
$Backend = Join-Path $Root 'backend'
$Frontend = Join-Path $Root 'frontend'
$PreviousEnv = $env:CIVICPULSE_ENV_FILE
$PreviousOrigin = $env:BROWSER_ORIGIN
$PreviousTarget = $env:CIVICPULSE_API_TARGET
$PreviousMode = $env:RUN_MODE
$RequestedMode = if ($Local) { 'local' } else { 'hosted' }
$RequestedStorage = if ($Local) { 'local' } else { 'supabase' }

function Invoke-Checked($Arguments) {
    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) { throw "CivicPulse preparation failed with exit code $LASTEXITCODE." }
}

function Get-FreePort([int]$Preferred) {
    foreach ($Port in @($Preferred, 0)) {
        $Listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Port)
        try {
            $Listener.Start()
            return $Listener.LocalEndpoint.Port
        } catch [Net.Sockets.SocketException] {
            if ($Port -eq 0) { throw }
        } finally { $Listener.Stop() }
    }
}

function Wait-Http($Url, $Process, $Description) {
    for ($Attempt = 0; $Attempt -lt 40; $Attempt++) {
        $Process.Refresh()
        if ($Process.HasExited) { throw "$Description exited. See .runtime logs." }
        try {
            return Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2
        } catch { Start-Sleep -Milliseconds 500 }
    }
    throw "$Description failed its health check. See .runtime logs."
}

function Save-State($Back, $Front, $BackendUrl, $FrontendUrl) {
    @{
        BackendId = $Back.Id
        BackendStarted = $Back.StartTime.ToUniversalTime().Ticks.ToString()
        FrontendId = $Front.Id
        FrontendStarted = $Front.StartTime.ToUniversalTime().Ticks.ToString()
        BackendUrl = $BackendUrl
        FrontendUrl = $FrontendUrl
        Local = [bool]$Local
    } | ConvertTo-Json | Set-Content -LiteralPath $State -Encoding UTF8
}

if (-not (Test-Path -LiteralPath $Python)) { throw 'Run setup.ps1 first.' }
if (Test-Path -LiteralPath $State) {
    $Saved = Get-Content -LiteralPath $State -Raw | ConvertFrom-Json
    foreach ($Side in 'Backend', 'Frontend') {
        $Existing = Get-Process -Id $Saved.("${Side}Id") -ErrorAction SilentlyContinue
        if ($Existing -and $Existing.StartTime.ToUniversalTime().Ticks.ToString() -eq $Saved.("${Side}Started")) {
            $RunningMode = if ($Saved.Local) { 'local' } else { 'hosted' }
            throw "CivicPulse is already running in $RunningMode mode. Use stop.ps1 before starting it in $RequestedMode mode."
        }
    }
}

New-Item -ItemType Directory -Path $Runtime -Force | Out-Null
$Back = $null
$Front = $null
try {
    $env:CIVICPULSE_ENV_FILE = if ($Local) { Join-Path $Runtime 'local.env' } else { Join-Path $Backend '.env' }
    $env:RUN_MODE = $RequestedMode
    $BackPort = Get-FreePort 8000
    $FrontPort = Get-FreePort 5173
    while ($FrontPort -eq $BackPort) { $FrontPort = Get-FreePort 0 }
    $BackUrl = "http://localhost:$BackPort"
    $FrontUrl = "http://localhost:$FrontPort"
    $env:BROWSER_ORIGIN = $FrontUrl
    $env:CIVICPULSE_API_TARGET = "http://127.0.0.1:$BackPort"
    if ($Local) { Invoke-Checked @((Join-Path $Root 'scripts/local_postgres.py'), 'start') }
    Push-Location $Backend
    try {
        Invoke-Checked @('-m', 'app.preflight')
        if ($Local) {
            Invoke-Checked @('-m', 'app.migrate')
            Invoke-Checked @('-m', 'app.seed')
        }
    } finally { Pop-Location }
    $Back = Start-Process -FilePath $Python -WorkingDirectory $Backend -WindowStyle Hidden -PassThru `
      -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$BackPort", '--no-access-log') `
      -RedirectStandardOutput (Join-Path $Runtime 'backend.out.log') -RedirectStandardError (Join-Path $Runtime 'backend.err.log')
    $Check = Wait-Http "$env:CIVICPULSE_API_TARGET/api/health" $Back 'FastAPI'
    $Health = $Check.Content | ConvertFrom-Json
    if ($Health.status -ne 'ok' -or -not $Health.postgis) { throw 'PostgreSQL/PostGIS health verification failed.' }
    if ($Health.mode -ne $RequestedMode -or $Health.storage -ne $RequestedStorage) {
        throw "FastAPI did not start with the requested database and storage profile ($RequestedMode)."
    }
    $Node = (Get-Command node.exe).Source
    $Front = Start-Process -FilePath $Node -WorkingDirectory $Frontend -WindowStyle Hidden -PassThru `
      -ArgumentList @('node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', "$FrontPort", '--strictPort') `
      -RedirectStandardOutput (Join-Path $Runtime 'frontend.out.log') -RedirectStandardError (Join-Path $Runtime 'frontend.err.log')
    $null = Wait-Http "http://127.0.0.1:$FrontPort/" $Front 'Vite'
    $ProxyCheck = Wait-Http "http://127.0.0.1:$FrontPort/api/health" $Front 'Vite API proxy'
    $ProxyHealth = $ProxyCheck.Content | ConvertFrom-Json
    if ($ProxyHealth.mode -ne $RequestedMode -or $ProxyHealth.storage -ne $RequestedStorage) {
        throw "Vite is not reaching the requested FastAPI profile ($RequestedMode)."
    }
    Save-State $Back $Front $BackUrl $FrontUrl
    Write-Host "CivicPulse: $FrontUrl"
    Write-Host "Administrator: $FrontUrl/admin/login"
    Write-Host "Guest tracking: $FrontUrl/track"
    Write-Host "FastAPI: $BackUrl"
    Write-Host "API docs: $BackUrl/docs"
    Write-Host "PostgreSQL/PostGIS connected ($($Health.mode)), classifier: $($Health.classifier)"
} catch {
    foreach ($Process in @($Front, $Back)) {
        if ($Process -and -not $Process.HasExited) {
            & taskkill.exe /PID $Process.Id /T /F | Out-Null
        }
    }
    throw
} finally {
    $env:CIVICPULSE_ENV_FILE = $PreviousEnv
    $env:BROWSER_ORIGIN = $PreviousOrigin
    $env:CIVICPULSE_API_TARGET = $PreviousTarget
    $env:RUN_MODE = $PreviousMode
}

if (-not $NoBrowser) {
    $Chrome = @(
        (Join-Path $env:ProgramFiles 'Google/Chrome/Application/chrome.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Google/Chrome/Application/chrome.exe'),
        (Join-Path $env:LOCALAPPDATA 'Google/Chrome/Application/chrome.exe')
    ) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if ($Chrome) { Start-Process -FilePath $Chrome -ArgumentList $FrontUrl }
    else { Write-Warning "Google Chrome was not found. Open $FrontUrl in a browser." }
}
