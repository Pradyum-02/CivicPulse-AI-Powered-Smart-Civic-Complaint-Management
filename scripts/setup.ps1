param([switch]$Local, [switch]$SkipModel)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
function Invoke-Checked($Program, $Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE." }
}

Push-Location $Root
try {
    $Python = (Get-Command python.exe).Source
    Get-Command node.exe, npm.cmd | Out-Null
    $Venv = Join-Path $Root '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $Venv)) { Invoke-Checked $Python @('-m', 'venv', '.venv') }
    Invoke-Checked $Venv @('-m', 'pip', 'install', '-r', 'backend/requirements-dev.txt')
    Push-Location (Join-Path $Root 'frontend')
    try { Invoke-Checked 'npm.cmd' @('ci', '--no-fund', '--no-audit') }
    finally { Pop-Location }
    if (-not (Test-Path -LiteralPath 'backend/.env')) {
        Copy-Item -LiteralPath 'backend/.env.example' -Destination 'backend/.env'
        $Key = & $Venv -c 'import secrets; print(secrets.token_urlsafe(48))'
        if ($LASTEXITCODE -ne 0) { throw 'Could not generate JWT_SECRET.' }
        $Config = [IO.File]::ReadAllText((Join-Path $Root 'backend/.env')).Replace('JWT_SECRET=', "JWT_SECRET=$Key")
        [IO.File]::WriteAllText((Join-Path $Root 'backend/.env'), $Config)
    }
    if (-not $SkipModel) { Invoke-Checked $Venv @('backend/setup_model.py') }
    if ($Local) { Invoke-Checked $Venv @('scripts/local_postgres.py', 'setup') }
    Write-Host 'CivicPulse dependencies are ready.'
} finally { Pop-Location }
