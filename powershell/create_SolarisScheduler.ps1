# ================================
# create_SolarisScheduler.ps1 v5
# Creates/updates 3 scheduled tasks:
#   - Solar1Min   (every minute)
#   - Solar15Min  (every 15 minutes)
#   - SolarDaily  (once per day at 23:57)
#
# Hardened for long-running server use:
# - Runs as SYSTEM with highest privileges
# - Uses project WorkingDirectory so .env is loaded reliably
# - Restarts failed task up to 3 times
# - Starts missed runs when machine comes back online
# ================================

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Write-Host "Installing Solaris scheduled tasks..." -ForegroundColor Cyan

# Resolve project root relative to this script (../)
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$scheduler = Join-Path $projectRoot "solaris_logger\scheduler.py"

$pythonCandidates = @(
    (Join-Path $projectRoot ".venv\Scripts\python.exe"),
    (Join-Path $projectRoot "venv\Scripts\python.exe")
)
$python = $pythonCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-Not $python) {
    Write-Host "ERROR: Python not found in .venv or venv under $projectRoot" -ForegroundColor Red
    exit 1
}

if (-Not (Test-Path $scheduler)) {
    Write-Host "ERROR: scheduler.py not found at $scheduler" -ForegroundColor Red
    exit 1
}

$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew

function Register-OrReplaceTask {
    param(
        [Parameter(Mandatory = $true)][string]$TaskName,
        [Parameter(Mandatory = $true)][Microsoft.Management.Infrastructure.CimInstance]$Trigger,
        [Parameter(Mandatory = $true)][string]$Mode
    )

    $action = New-ScheduledTaskAction `
        -Execute $python `
        -Argument "-m solaris_logger.scheduler --mode $Mode --timeout 30" `
        -WorkingDirectory $projectRoot

    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    }

    Register-ScheduledTask `
        -TaskName $TaskName `
        -Action $action `
        -Trigger $Trigger `
        -Principal $principal `
        -Settings $settings | Out-Null
}

# Every 1 minute (long-lived repeating trigger)
$repeatStart = (Get-Date).AddMinutes(1)
$repeatDuration = New-TimeSpan -Days 3650
$trigger1Min = New-ScheduledTaskTrigger `
    -Once `
    -At $repeatStart `
    -RepetitionInterval (New-TimeSpan -Minutes 1) `
    -RepetitionDuration $repeatDuration
Register-OrReplaceTask -TaskName "Solar1Min" -Trigger $trigger1Min -Mode "1min"

# Every 15 minutes (long-lived repeating trigger)
$trigger15Min = New-ScheduledTaskTrigger `
    -Once `
    -At $repeatStart `
    -RepetitionInterval (New-TimeSpan -Minutes 15) `
    -RepetitionDuration $repeatDuration
Register-OrReplaceTask -TaskName "Solar15Min" -Trigger $trigger15Min -Mode "15min"

# Daily at 23:57
$triggerDaily = New-ScheduledTaskTrigger -Daily -At "11:57 PM"
Register-OrReplaceTask -TaskName "SolarDaily" -Trigger $triggerDaily -Mode "daily"

Write-Host "Solaris scheduled tasks installed successfully." -ForegroundColor Green
Write-Host "Project root: $projectRoot"
Write-Host "Python: $python"
Write-Host ""
Write-Host "To verify tasks:" -ForegroundColor Cyan
Write-Host "  Get-ScheduledTask -TaskName Solar1Min, Solar15Min, SolarDaily"
Write-Host ""
Write-Host "To inspect recent runs:" -ForegroundColor Cyan
Write-Host "  Get-ScheduledTaskInfo -TaskName Solar1Min"
Write-Host "  Get-ScheduledTaskInfo -TaskName Solar15Min"
Write-Host "  Get-ScheduledTaskInfo -TaskName SolarDaily"
