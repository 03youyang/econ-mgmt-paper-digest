<#
.SYNOPSIS
    Register a Windows Task Scheduler job to run the paper digest every day at 08:00 AM.
#>
param(
    [string]$Time = "08:00",
    [string]$TaskName = "EconMgmtPaperDigestDaily"
)

$ErrorActionPreference = "Stop"
$ScriptPath = Join-Path $PSScriptRoot "run_daily.ps1"

$Action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$ScriptPath`""

$Trigger = New-ScheduledTaskTrigger -Daily -At $Time
$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Daily Economics, Finance & Management Top Journal + NBER Working Paper email digest" `
    -Force

Write-Host "Scheduled task '$TaskName' installed! It will run every day at $Time."
Write-Host "To test immediately: Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "To remove later    : Unregister-ScheduledTask -TaskName '$TaskName' -Confirm:`$false"
