"""Solaris Dashboard - Real-time GivEnergy telemetry visualization."""

import logging
from dash import Dash, callback, Input, Output, State, no_update
import dash_bootstrap_components as dbc
from plotly.subplots import make_subplots
import plotly.graph_objects as go
import pandas as pd

from datetime import date, datetime

from solaris_dashboard.layout import create_layout, create_metric_card, create_battery_card
from solaris_dashboard.database import (
    query_summary_1min_for_date,
    query_state_changes,
    query_freshness_log,
    get_latest_metrics,
)


def create_power_flow_graph(df):
    """Create comprehensive power flow graph with stacked areas and overlays."""
    # Prepare data
    pv = df[df["metric"] == "pv_power"].sort_values("timestamp")
    grid = df[df["metric"] == "grid_power"].sort_values("timestamp")
    battery = df[df["metric"] == "battery_power"].sort_values("timestamp")
    load = df[df["metric"] == "load_power"].sort_values("timestamp")
    soc = df[df["metric"] == "soc"].sort_values("timestamp")
    
    # Create subplots with secondary y-axis for SOC %
    fig = make_subplots(
        specs=[[{"secondary_y": True}]],
        subplot_titles=("Power Flow (W) & Battery %",)
    )
    
    # Stack areas: positive (generation/discharge) vs negative (consumption/charge)
    if not pv.empty:
        fig.add_trace(
            go.Scatter(
                x=pv["timestamp"], y=pv["kw"],
                name="PV Power",
                mode="lines",
                line=dict(color="rgba(255, 193, 7, 0)"),
                fillcolor="rgba(255, 193, 7, 0.6)",
                fill="tonexty",
            ),
            secondary_y=False
        )
    
    if not battery.empty:
        # Split discharge (positive) and charge (negative)
        discharge = battery.copy()
        discharge.loc[discharge["kw"] < 0, "kw"] = 0
        fig.add_trace(
            go.Scatter(
                x=discharge["timestamp"], y=discharge["kw"],
                name="Battery Discharge",
                mode="lines",
                line=dict(color="rgba(76, 175, 80, 0)"),
                fillcolor="rgba(76, 175, 80, 0.6)",
                fill="tonexty",
                stackgroup="positive"
            ),
            secondary_y=False
        )
        
        charge = battery.copy()
        charge["kw"] = charge["kw"].apply(lambda x: max(0, -x))
        fig.add_trace(
            go.Scatter(
                x=charge["timestamp"], y=-charge["kw"],
                name="Battery Charge",
                mode="lines",
                line=dict(color="rgba(33, 150, 243, 0)"),
                fillcolor="rgba(33, 150, 243, 0.6)",
                fill="tonexty",
                stackgroup="negative"
            ),
            secondary_y=False
        )
    
    if not grid.empty:
        # Split export (positive) and import (negative)
        export = grid.copy()
        export.loc[export["kw"] < 0, "kw"] = 0
        fig.add_trace(
            go.Scatter(
                x=export["timestamp"], y=export["kw"],
                name="Grid Export",
                mode="lines",
                line=dict(color="rgba(244, 67, 54, 0)"),
                fillcolor="rgba(244, 67, 54, 0.6)",
                fill="tonexty",
                stackgroup="positive"
            ),
            secondary_y=False
        )
        
        import_data = grid.copy()
        import_data["kw"] = import_data["kw"].apply(lambda x: max(0, -x))
        fig.add_trace(
            go.Scatter(
                x=import_data["timestamp"], y=-import_data["kw"],
                name="Grid Import",
                mode="lines",
                line=dict(color="rgba(156, 39, 176, 0)"),
                fillcolor="rgba(156, 39, 176, 0.6)",
                fill="tonexty",
                stackgroup="negative"
            ),
            secondary_y=False
        )
    
    if not load.empty:
        fig.add_trace(
            go.Scatter(
                x=load["timestamp"], y=-load["kw"],
                name="Load Power",
                mode="lines",
                line=dict(color="rgba(0, 188, 212, 0)"),
                fillcolor="rgba(0, 188, 212, 0.6)",
                fill="tonexty",
                stackgroup="negative"
            ),
            secondary_y=False
        )
    
    # Overlay SOC % on secondary axis
    if not soc.empty:
        fig.add_trace(
            go.Scatter(
                x=soc["timestamp"], y=soc["kw"],
                name="Battery %",
                mode="lines",
                line=dict(color="rgba(0, 0, 0, 0.7)", width=3),
                hovertemplate="<b>Battery %</b><br>%{x}<br>%{y:.1f}%<extra></extra>"
            ),
            secondary_y=True
        )
    
    fig.update_layout(
        uirevision="keep",
        hovermode="x unified",
        margin=dict(l=50, r=20, t=90, b=50),
        template="plotly_white",
        height=520,
        legend=dict(orientation="h", yanchor="bottom", y=1.12, xanchor="right", x=1)
    )
    
    fig.update_xaxes(title_text="Time")
    fig.update_yaxes(title_text="Power (W)", secondary_y=False)
    fig.update_yaxes(title_text="Battery (%)", secondary_y=True, range=[0, 100])
    
    return fig

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Dash app
app = Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1"}
    ]
)

# Set app layout
app.layout = create_layout  # callable: evaluated per page load so "today" is current


# Callbacks
@app.callback(
    [Output("metrics-row", "children"),
     Output("power-flow-graph", "figure"),
     Output("power-graph", "figure"),
     Output("soc-graph", "figure"),
     Output("energy-graph", "figure"),
     Output("freshness-table", "children"),
     Output("state-changes-table", "children"),
     Output("date-picker", "date")],
    [Input("interval-component", "n_intervals"),
     Input("btn-today", "n_clicks"),
     Input("date-picker", "date")],
    State("time-range-store", "data"),
    prevent_initial_call=False
)
def update_dashboard(n_intervals, btn_today, picked_date, time_range):
    """Update all dashboard components."""
    try:
        from dash import ctx
        selected_date = date.today()

        if ctx.triggered:
            trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]
            if trigger_id == "btn-today":
                selected_date = date.today()
            elif trigger_id == "date-picker" and picked_date:
                selected_date = date.fromisoformat(picked_date[:10])
            else:
                # interval refresh - only refresh while viewing today
                if picked_date:
                    selected_date = date.fromisoformat(picked_date[:10])
                if selected_date != date.today():
                    # viewing history - pause auto-refresh until today is selected
                    return (no_update,) * 8
        
        time_range = {"date": selected_date.isoformat()}
        df = query_summary_1min_for_date(selected_date)

        # Get latest metrics
        latest = get_latest_metrics()
        
        # Create metric cards
        # Build lookup for quick access by metric name
        latest_lookup = {row["metric"]: row for _, row in latest.iterrows()}

        # Fixed order: Battery Charge, Solar Panel Power, House Consumption, Grid Power
        metric_cards = []
        card_defs = [
            ("battery_power",  "Battery Power",        "W", "primary"),
            ("pv_power",       "Solar Panel Power",    "W", "success"),
            ("load_power",     "House Consumption",    "W", "warning"),
            ("grid_power",     "Grid Power",           "W", "info"),
        ]
        # Battery charge card first with special styling
        soc_row = latest_lookup.get("soc")
        soc_value = soc_row["kw"] if soc_row is not None else None
        metric_cards = [create_battery_card(soc_value)]
        for metric_key, label, unit, color in card_defs:
            row = latest_lookup.get(metric_key)
            value = row["kw"] if row is not None else 0.0
            metric_cards.append(create_metric_card(label, value, unit, color))

        # Power flow graph (new comprehensive view)
        power_flow_fig = create_power_flow_graph(df)

        # Power graph
        power_df = df[df["metric"].isin(["pv_power", "battery_power", "grid_power"])]
        power_fig = go.Figure()
        for metric in ["pv_power", "battery_power", "grid_power"]:
            data = power_df[power_df["metric"] == metric]
            if not data.empty:
                power_fig.add_trace(
                    go.Scatter(
                        x=data["timestamp"],
                        y=data["kw"],
                        mode="lines",
                        name=metric.replace("_", " ").title(),
                        hovertemplate="<b>%{fullData.name}</b><br>%{x}<br>%{y:.2f}W<extra></extra>"
                    )
                )
        power_fig.update_layout(
            uirevision="keep",
            hovermode="x unified",
            margin=dict(l=50, r=20, t=20, b=50),
            template="plotly_white"
        )

        # SOC graph
        soc_df = df[df["metric"] == "soc"]
        soc_fig = go.Figure(
            go.Scatter(
                x=soc_df["timestamp"],
                y=soc_df["kw"],
                mode="lines",
                name="Battery SOC",
                fill="tozeroy",
                line=dict(color="rgb(55, 128, 191)"),
                hovertemplate="<b>Battery SOC</b><br>%{x}<br>%{y:.1f}%<extra></extra>"
            )
        )
        soc_fig.update_layout(
            hovermode="x unified",
            margin=dict(l=50, r=20, t=20, b=50),
            template="plotly_white",
            yaxis=dict(range=[0, 100])
        )

        # Energy graph
        energy_df = df[df["metric"].isin(["pv_power", "battery_power", "grid_power"])]
        energy_fig = go.Figure()
        for metric in ["pv_power", "battery_power", "grid_power"]:
            data = energy_df[energy_df["metric"] == metric].sort_values("timestamp")
            if not data.empty:
                energy_fig.add_trace(
                    go.Scatter(
                        x=data["timestamp"],
                        y=data["cumulative_kwh"],
                        mode="lines",
                        name=f"{metric.replace('_', ' ').title()} (Cumulative)",
                        hovertemplate="<b>%{fullData.name}</b><br>%{x}<br>%{y:.2f}kWh<extra></extra>"
                    )
                )
        energy_fig.update_layout(
            uirevision="keep",
            hovermode="x unified",
            margin=dict(l=50, r=20, t=20, b=50),
            template="plotly_white"
        )

        # Freshness table
        freshness_df = query_freshness_log(hours=24)
        freshness_table = dbc.Table.from_dataframe(
            freshness_df.head(10)[["timestamp", "event_type", "max_cache_age_seconds", "message"]],
            striped=True,
            bordered=True,
            hover=True,
            responsive=True,
            size="sm",
            className="text-muted"
        ) if not freshness_df.empty else "No data"

        # State changes table
        state_df = query_state_changes(limit=20)
        state_table = dbc.Table.from_dataframe(
            state_df[["timestamp", "state_key", "state_value"]],
            striped=True,
            bordered=True,
            hover=True,
            responsive=True,
            size="sm",
            className="text-muted"
        ) if not state_df.empty else "No state changes"

        return metric_cards, power_flow_fig, power_fig, soc_fig, energy_fig, freshness_table, state_table, selected_date.isoformat()

    except Exception as e:
        logger.error(f"Dashboard update error: {e}")
        return [], go.Figure(), go.Figure(), go.Figure(), go.Figure(), f"Error: {e}", f"Error: {e}", date.today().isoformat()


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=8050)
