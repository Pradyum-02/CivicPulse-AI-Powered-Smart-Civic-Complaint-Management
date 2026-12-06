param([switch]$Local, [switch]$SkipModel)
& (Join-Path $PSScriptRoot 'scripts/setup.ps1') @PSBoundParameters
