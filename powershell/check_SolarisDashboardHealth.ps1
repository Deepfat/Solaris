Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$taskName = "SolarDashboard"
$healthUrl = "http://127.0.0.1:8050"
$timeoutSec = 8

function Write-Log {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Output "$timestamp [SolarDashboardHealth] $Message"
}

function Ensure-DashboardRunning {
    try {
        Start-ScheduledTask -TaskName $taskName -ErrorAction Stop
        Write-Log "Started task '$taskName'."
    }
    catch {
        Write-Log "Failed to start task '$taskName': $($_.Exception.Message)"
    }
}

try {
    $response = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec $timeoutSec
    if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
        Write-Log "Healthy (HTTP $($response.StatusCode))."
        exit 0
    }

    Write-Log "Unhealthy response (HTTP $($response.StatusCode)); restarting task."
}
catch {
    Write-Log "Health probe failed: $($_.Exception.Message); restarting task."
}

try {
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
}
catch {
    Write-Log "Stop-ScheduledTask warning: $($_.Exception.Message)"
}

Ensure-DashboardRunning
exit 0
