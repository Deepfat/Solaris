# ================================
# create_SolarisDashboardHealthTask.ps1
# Creates/updates one scheduled task:
#   - SolarDashboardHealth (every 2 minutes)
#
# Uses check_SolarisDashboardHealth.ps1 to:
# - Probe http://127.0.0.1:8050
# - Restart SolarDashboard task if unhealthy
# ================================

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Write-Host "Installing Solaris Dashboard health task..." -ForegroundColor Cyan

$healthTaskName = "SolarDashboardHealth"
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

$healthScript = Join-Path $projectRoot "powershell\check_SolarisDashboardHealth.ps1"
if (-Not (Test-Path $healthScript)) {
    Write-Host "ERROR: Health script not found at $healthScript" -ForegroundColor Red
    exit 1
}

$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew

$trigger = New-ScheduledTaskTrigger `
    -Once `
    -At ((Get-Date).AddMinutes(1)) `
    -RepetitionInterval (New-TimeSpan -Minutes 2) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$healthScript`"" `
    -WorkingDirectory $projectRoot

if (Get-ScheduledTask -TaskName $healthTaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $healthTaskName -Confirm:$false
}

Register-ScheduledTask `
    -TaskName $healthTaskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings | Out-Null

Write-Host "Solaris Dashboard health task installed successfully." -ForegroundColor Green
Write-Host "Project root: $projectRoot"
Write-Host ""
Write-Host "Useful commands:" -ForegroundColor Cyan
Write-Host "  Start-ScheduledTask -TaskName SolarDashboardHealth"
Write-Host "  Get-ScheduledTaskInfo -TaskName SolarDashboardHealth"
