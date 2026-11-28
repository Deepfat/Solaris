# Solaris Dashboard

Real-time visualization of GivEnergy inverter telemetry from SQL Server.

## Quick Start

### 1. Install Dependencies

```bash
pip install -r ./requirements.txt
```

### 2. Run Dashboard

```bash
python -m solaris_dashboard.app
```

Dashboard runs at: **http://localhost:8050**

## Always-On Autostart (Windows)

Run the dashboard as a startup task so it survives reboot and Windows updates.

### 1. Install all Solaris tasks (Admin PowerShell)

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
& "C:\Projects\Solaris\powershell\create_SolarisAllTasks.ps1"
```

### 2. Start it now (without reboot)

```powershell
Start-ScheduledTask -TaskName SolarDashboard
```

### 3. Verify status

```powershell
Get-ScheduledTask -TaskName SolarDashboard | Select-Object TaskName, State
Get-ScheduledTaskInfo -TaskName SolarDashboard
```

`LastTaskResult = 0` means the task launched successfully.

### 4. Reboot test (recommended once)

- Reboot the server
- Re-run `Get-ScheduledTaskInfo -TaskName SolarDashboard`
- Open `http://<server-ip>:8050` from another machine

### 5. After code/venv updates

Re-run installer to refresh path/settings:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
& "C:\Projects\Solaris\powershell\create_SolarisAllTasks.ps1"
```

### Health watchdog (auto-restart)

The setup above also installs `SolarDashboardHealth`, which runs every 2 minutes and:

- Checks `http://127.0.0.1:8050`
- If unhealthy/unreachable, restarts `SolarDashboard`

Check watchdog status:

```powershell
Get-ScheduledTask -TaskName SolarDashboardHealth | Select-Object TaskName, State
Get-ScheduledTaskInfo -TaskName SolarDashboardHealth
```

Run watchdog once manually:

```powershell
Start-ScheduledTask -TaskName SolarDashboardHealth
```

### Optional: allow remote access through firewall

If dashboard is not reachable from other devices, open TCP 8050:

```powershell
New-NetFirewallRule -DisplayName "Solaris Dashboard 8050" -Direction Inbound -Protocol TCP -LocalPort 8050 -Action Allow
```

## Features

- **Live Metrics** — PV Power, Battery Power, Grid Power, Battery SOC
- **Power Output Graph** — Real-time power flows (1H, 6H, 24H, 7D, 30D views)
- **Battery SOC Trend** — State of charge over time
- Battery SOC uses the inverter's whole-system `Power/Power/SOC` MQTT reading.
  Previously recorded individual-battery SOC values remain in historical charts.
- **Cumulative Energy** — kWh generation tracking
- **Data Freshness Audit** — MQTT staleness events
- **State Changes** — Inverter mode transitions

## Time Range Buttons

- **1H** — Last 1-minute readings (live)
- **6H** — Last 1-minute readings
- **24H** — Last 1-minute readings
- **7D** — Aggregated 15-minute readings
- **30D** — Daily aggregated readings

## Architecture

- `database.py` — SQL queries for all tables (summary_1min, summary_15min, etc.)
- `layout.py` — Dashboard UI components (Bootstrap grid, cards, graphs)
- `app.py` — Dash callbacks and update logic

## Database Tables Used

- `summary_1min` — Instantaneous power metrics (1-min intervals)
- `summary_15min` — Aggregated power (15-min intervals)
- `summary_daily` — Daily energy totals
- `inverter_state_changes` — Mode transitions (charging/discharging)
- `data_freshness_log` — MQTT staleness audit trail
