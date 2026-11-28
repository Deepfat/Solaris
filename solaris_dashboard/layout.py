"""Dashboard layout definition."""

from datetime import date, timedelta

import dash_bootstrap_components as dbc
from dash import dcc, html

from solaris_dashboard.database import get_latest_metrics


def create_metric_card(metric_name, value, unit="", color="primary"):
    """Create a metric card."""
    return dbc.Col(
        dbc.Card(
            dbc.CardBody([
                html.H6(metric_name, className="card-title text-muted small"),
                html.H3(f"{value:.1f}", className=f"text-{color} mb-0"),
                html.Small(unit, className="text-muted"),
            ], className="py-3 px-3 d-flex flex-column justify-content-center"),
            className="mb-3",
            style={"minHeight": "120px"}
        ),
        width=True
    )


def create_battery_card(soc_value):
    """Create a battery charge card with colour-coded icon and progress bar."""
    if soc_value is None:
        return dbc.Col(
            dbc.Card(
                dbc.CardBody([
                    html.H6("Battery Charge", className="card-title text-muted small"),
                    html.H3("Unavailable", className="text-muted mb-0"),
                ], className="py-3 px-3 d-flex flex-column justify-content-center"),
                className="mb-3",
                style={"minHeight": "120px"}
            ),
            width=True
        )

    soc = float(soc_value)

    if soc < 40:
        color = "danger"
        icon = "🪫"
    elif soc < 80:
        color = "warning"
        icon = "🔋"
    else:
        color = "success"
        icon = "🔋"

    return dbc.Col(
        dbc.Card(
            dbc.CardBody([
                html.H6("Battery Charge", className="card-title text-muted small"),
                html.Div([
                    html.Span(icon, style={"fontSize": "2.5rem", "lineHeight": "1"}),
                    html.H3(
                        f" {soc:.1f}%",
                        className=f"text-{color} mb-0 d-inline align-middle ms-2"
                    ),
                ], className="d-flex align-items-center mb-2"),
                dbc.Progress(
                    value=soc,
                    color=color,
                    style={"height": "6px"},
                    className="mt-1"
                ),
            ], className="py-3 px-3 d-flex flex-column justify-content-center"),
            className="mb-3",
            style={"minHeight": "120px"}
        ),
        width=True
    )


def create_layout():
    """Create the main dashboard layout."""
    return dbc.Container(
        fluid=True,
        children=[
            # Header
            dbc.Row(
                dbc.Col([
                    html.H1("⚡ Solaris Dashboard", className="mt-4 mb-2"),
                    html.P("Real-time GivEnergy inverter telemetry", className="text-muted mb-4"),
                ], width=12),
            ),

            # Live Metrics
            dbc.Row(
                dbc.Col([
                    html.H5("📊 Live Metrics (Last 1-Min Read)", className="mb-3"),
                ], width=12),
            ),

            dbc.Row(
                id="metrics-row",
                className="mb-4"
            ),

            # Date Selector
            dbc.Row(
                dbc.Col([
                    dbc.Row([
                        dbc.Col([
                            dbc.Button("Today", id="btn-today", color="primary", size="sm", className="me-2"),
                        ], width="auto"),
                        dbc.Col([
                            dcc.DatePickerSingle(
                                id="date-picker",
                                date=date.today(),
                                min_date_allowed=date.today() - timedelta(days=6),
                                max_date_allowed=date.today(),
                                display_format="DD MMM YYYY",
                                clearable=False,
                            ),
                        ], width="auto"),
                        dbc.Col(
                            html.Small("Data available for last 7 days", className="text-muted"),
                            width="auto", className="align-self-center"
                        ),
                    ], align="center", className="mb-3"),
                ], width=12),
            ),

            # Charts
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H5("⚡ Power Flow (Stacked + Battery %)", className="card-title"),
                            dcc.Loading(
                                dcc.Graph(id="power-flow-graph", style={"height": "500px"}),
                                type="default"
                            ),
                        ]),
                    ]),
                ], width=12, className="mb-4"),
            ]),

            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H5("Power Output (W)", className="card-title"),
                            dcc.Loading(
                                dcc.Graph(id="power-graph", style={"height": "400px"}),
                                type="default"
                            ),
                        ]),
                    ]),
                ], width=12, lg=6, className="mb-4"),

                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H5("Battery State of Charge (%)", className="card-title"),
                            dcc.Loading(
                                dcc.Graph(id="soc-graph", style={"height": "400px"}),
                                type="default"
                            ),
                        ]),
                    ]),
                ], width=12, lg=6, className="mb-4"),
            ]),

            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H5("Cumulative Energy (kWh)", className="card-title"),
                            dcc.Loading(
                                dcc.Graph(id="energy-graph", style={"height": "400px"}),
                                type="default"
                            ),
                        ]),
                    ]),
                ], width=12, lg=6, className="mb-4"),

                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H5("Data Freshness", className="card-title"),
                            dcc.Loading(
                                html.Div(id="freshness-table"),
                                type="default"
                            ),
                        ]),
                    ]),
                ], width=12, lg=6, className="mb-4"),
            ]),

            # State Changes
            dbc.Row(
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H5("🔄 Recent State Changes", className="card-title"),
                            dcc.Loading(
                                html.Div(id="state-changes-table"),
                                type="default"
                            ),
                        ]),
                    ]),
                ], width=12, className="mb-4"),
            ),

            # Auto-refresh interval
            dcc.Interval(
                id="interval-component",
                interval=30*1000,  # Update every 30 seconds
                n_intervals=0
            ),

            # Hidden store for selected date
            dcc.Store(id="time-range-store", data={"date": date.today().isoformat()}),
        ],
        className="py-4"
    )
