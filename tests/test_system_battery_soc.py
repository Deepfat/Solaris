from types import SimpleNamespace

import pandas as pd

from solaris_dashboard import app as dashboard
from solaris_logger.cache import TelemetryCache
from solaris_logger.mqtt_broker import MQTTBroker


def send_message(broker, topic, value):
    msg = SimpleNamespace(topic=topic, payload=str(value).encode("utf-8"))
    broker._on_message(None, None, msg)


def test_system_soc_is_not_overwritten_by_individual_battery():
    cache = TelemetryCache()
    broker = MQTTBroker(cache)
    prefix = "GivEnergy/inverter"

    send_message(broker, f"{prefix}/Power/Power/SOC", 15)
    send_message(broker, f"{prefix}/Battery_Details/battery/Battery_SOC", 39)
    send_message(broker, f"{prefix}/raw/battery/f_soc", 39)
    send_message(broker, f"{prefix}/Battery_Details/battery/soc", 39)
    send_message(broker, f"{prefix}/Control/SOC", 90)

    assert cache.get_value("soc") == 15
    send_message(broker, f"{prefix}/Power/Power/SOC", 0)
    assert cache.get_value("soc") == 0


def test_individual_battery_soc_is_not_used_as_system_soc():
    cache = TelemetryCache()
    broker = MQTTBroker(cache)

    send_message(broker, "GivEnergy/inverter/Battery_Details/battery/Battery_SOC", 39)
    send_message(broker, "GivEnergy/inverter/raw/battery/f_soc", 39)

    assert cache.get_value("soc") is None


def test_dashboard_displays_recorded_system_soc(monkeypatch):
    timestamp = pd.Timestamp("2026-11-28 12:00:00")
    readings = pd.DataFrame(
        [{"timestamp": timestamp, "metric": "soc", "kw": 15.0, "cumulative_kwh": 0.0}]
    )
    monkeypatch.setattr("dash.ctx", SimpleNamespace(triggered=[]))
    monkeypatch.setattr(dashboard, "query_summary_1min_for_date", lambda date: readings)
    monkeypatch.setattr(dashboard, "get_latest_metrics", lambda: readings)
    monkeypatch.setattr(dashboard, "query_freshness_log", lambda hours: pd.DataFrame())
    monkeypatch.setattr(dashboard, "query_state_changes", lambda limit: pd.DataFrame())

    cards, power_flow, _, soc_graph, *_ = dashboard.update_dashboard(0, 0, None, None)

    card_body = cards[0].children.children
    assert card_body.children[1].children[1].children == " 15.0%"
    assert card_body.children[2].value == 15
    assert list(next(trace for trace in power_flow.data if trace.name == "Battery %").y) == [15]
    assert list(soc_graph.data[0].y) == [15]


def test_missing_soc_is_not_displayed_as_zero(monkeypatch):
    readings = pd.DataFrame(columns=["timestamp", "metric", "kw", "cumulative_kwh"])
    monkeypatch.setattr("dash.ctx", SimpleNamespace(triggered=[]))
    monkeypatch.setattr(dashboard, "query_summary_1min_for_date", lambda date: readings)
    monkeypatch.setattr(dashboard, "get_latest_metrics", lambda: readings)
    monkeypatch.setattr(dashboard, "query_freshness_log", lambda hours: pd.DataFrame())
    monkeypatch.setattr(dashboard, "query_state_changes", lambda limit: pd.DataFrame())

    cards, *_ = dashboard.update_dashboard(0, 0, None, None)

    assert cards[0].children.children.children[1].children == "Unavailable"
