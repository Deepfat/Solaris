# ================================
# create_SolarisAllTasks.ps1
# One-shot installer for all Solaris scheduled tasks:
#   - Solar1Min
#   - Solar15Min
#   - SolarDaily
#   - SolarDashboard
#   - SolarDashboardHealth
# ================================

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Write-Host "Installing all Solaris scheduled tasks..." -ForegroundColor Cyan

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$schedulerInstaller = Join-Path $projectRoot "powershell\create_SolarisScheduler.ps1"
$dashboardInstaller = Join-Path $projectRoot "powershell\create_SolarisDashboardStartupTask.ps1"

if (-Not (Test-Path $schedulerInstaller)) {
    Write-Host "ERROR: Missing scheduler installer: $schedulerInstaller" -ForegroundColor Red
    exit 1
}

if (-Not (Test-Path $dashboardInstaller)) {
    Write-Host "ERROR: Missing dashboard installer: $dashboardInstaller" -ForegroundColor Red
    exit 1
}

& powershell -NoProfile -ExecutionPolicy Bypass -File $schedulerInstaller
& powershell -NoProfile -ExecutionPolicy Bypass -File $dashboardInstaller -InstallHealthTask

Write-Host "Starting all Solaris tasks..." -ForegroundColor Cyan
$taskNames = @("Solar1Min", "Solar15Min", "SolarDaily", "SolarDashboard", "SolarDashboardHealth")
foreach ($name in $taskNames) {
    try {
        Start-ScheduledTask -TaskName $name -ErrorAction Stop
        Write-Host "Started: $name" -ForegroundColor Green
    }
    catch {
        Write-Host "Start warning for ${name}: $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "Current task states:" -ForegroundColor Cyan
Get-ScheduledTask -TaskName $taskNames |
    Select-Object TaskName, State |
    Format-Table -AutoSize

Write-Host ""
Write-Host "Recent run status:" -ForegroundColor Cyan
($taskNames | ForEach-Object { Get-ScheduledTaskInfo -TaskName $_ }) |
    Select-Object TaskName, LastRunTime, LastTaskResult, NextRunTime |
    Format-Table -AutoSize

Write-Host ""
Write-Host "All Solaris tasks provisioned." -ForegroundColor Green
