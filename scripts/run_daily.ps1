<#
.SYNOPSIS
    Run the daily Econ/Finance/Management paper digest on Windows.
#>
param(
    [switch]$DryRun,
    [int]$Days = 3
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$pyCmd = $null
foreach ($candidate in @("python", "py")) {
    $found = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($found -and $found.Source -notlike "*WindowsApps*") {
        $pyCmd = $found.Source
        break
    }
}
if (-not $pyCmd) {
    $localPy = Get-Item "$env:LOCALAPPDATA\Programs\Python\Python*\python.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1
    if ($localPy) {
        $pyCmd = $localPy.FullName
    }
}

if (-not $pyCmd) {
    Write-Error "Python 3 not found. Install it with: winget install Python.Python.3.12"
    exit 1
}

$argsList = @("src\main.py", "--days", "$Days")
if ($DryRun) {
    $argsList += "--dry-run"
}

& $pyCmd @argsList
exit $LASTEXITCODE
