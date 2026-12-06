param([switch]$Local, [switch]$NoBrowser)
& (Join-Path $PSScriptRoot 'scripts/start.ps1') @PSBoundParameters
