# ================================
# create_SolarisDashboardStartupTask.ps1
# Creates/updates one scheduled task:
#   - SolarDashboard (at startup)
#
# Service-style behavior:
# - Runs as SYSTEM with highest privileges
# - Starts at boot (no user logon required)
# - Uses project WorkingDirectory so .env is loaded reliably
# - Restarts on failure up to 3 times
# ================================

param(
    [switch]$InstallHealthTask
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Write-Host "Installing Solaris Dashboard startup task..." -ForegroundColor Cyan

$taskName = "SolarDashboard"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

$pythonCandidates = @(
    (Join-Path $projectRoot ".venv\Scripts\python.exe"),
    (Join-Path $projectRoot "venv\Scripts\python.exe")
)
$python = $pythonCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-Not $python) {
    Write-Host "ERROR: Python not found in .venv or venv under $projectRoot" -ForegroundColor Red
    exit 1
}

$dashboardModuleCheck = Join-Path $projectRoot "solaris_dashboard\app.py"
if (-Not (Test-Path $dashboardModuleCheck)) {
    Write-Host "ERROR: Dashboard entrypoint not found at $dashboardModuleCheck" -ForegroundColor Red
    exit 1
}

$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Hours 0) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew

$trigger = New-ScheduledTaskTrigger -AtStartup
# Delay startup slightly so network/SQL services can settle after boot.
$trigger.Delay = "PT30S"

$action = New-ScheduledTaskAction `
    -Execute $python `
    -Argument "-m solaris_dashboard.app" `
    -WorkingDirectory $projectRoot

if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
}

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings | Out-Null

Write-Host "Solaris Dashboard startup task installed successfully." -ForegroundColor Green
Write-Host "Project root: $projectRoot"
Write-Host "Python: $python"
Write-Host ""
Write-Host "Useful commands:" -ForegroundColor Cyan
Write-Host "  Start-ScheduledTask -TaskName SolarDashboard"
Write-Host "  Stop-ScheduledTask -TaskName SolarDashboard"
Write-Host "  Get-ScheduledTaskInfo -TaskName SolarDashboard"

if ($InstallHealthTask) {
    $healthInstaller = Join-Path $projectRoot "powershell\create_SolarisDashboardHealthTask.ps1"
    if (-Not (Test-Path $healthInstaller)) {
        Write-Host "WARNING: Health installer not found at $healthInstaller" -ForegroundColor Yellow
    }
    else {
        Write-Host "Installing health watchdog task..." -ForegroundColor Cyan
        & powershell -NoProfile -ExecutionPolicy Bypass -File $healthInstaller
    }
}
