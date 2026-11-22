"""Offline monitoring tests: no actual broker, HTTP or DB connection."""
from __future__ import annotations

from fastapi.testclient import TestClient

from ingestion.app import app
from monitoring.stats import MetricsRecorder, nearest_rank
from monitoring import snapshot as monitor
from sensors import api as sensor_api
from ingestion import app as ingestion_module


def test_percentiles_empty_and_nearest_rank():
    assert nearest_rank([], 0.95) is None
    assert nearest_rank([8, 2, 6, 4, 10], 0.5) == 6
    assert nearest_rank([8, 2, 6, 4, 10], 0.95) == 10


def test_rates_and_failure_totals():
    clock = [100.0]
    stats = MetricsRecorder(clock=lambda: clock[0])
    clock[0] = 110.0
    stats.request("vaccination")
    stats.success("vaccination", 5, 120.0)
    stats.request("sensor")
    stats.failure("sensor")
    clock[0] = 120.0
    result = stats.snapshot()
    assert result["vaccination"]["confirmed_records"] == 5
    assert result["vaccination"]["confirmed_records_per_second"] == 0.25
    assert result["vaccination"]["ack_latency_ms"]["p95"] == 120.0
    assert result["sensor"]["failed_requests"] == 1
    assert result["sensor"]["confirmed_records"] == 0


def test_rolling_window_expires_old_events():
    clock = [0.0]
    stats = MetricsRecorder(clock=lambda: clock[0])
    stats.success("sensor", 1, 20)
    clock[0] = 61.0
    result = stats.snapshot()
    assert result["sensor"]["confirmed_records"] == 1
    assert result["sensor"]["confirmed_records_in_window"] == 0
    assert result["sensor"]["ack_latency_ms"]["p95"] is None


def test_existing_metrics_endpoint_kept():
    client = TestClient(app)
    assert client.get("/metrics").status_code == 200
    r = client.get("/metrics/detailed")
    assert r.status_code == 200
    assert "vaccination" in r.json()
    assert "sensor" in r.json()
    assert "ack_latency_ms" in r.json()["vaccination"]


def test_sensor_endpoint_records_confirmed_latency(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(sensor_api, "publish_sensor", lambda reading: 47.125)
    payload = {"sensor_id": "SYN-SENSOR-0001", "facility_id": "F0001",
               "ts": "2026-11-22T12:00:00+00:00", "temp_c": 5}
    before = client.get("/metrics/detailed").json()["sensor"]["confirmed_records"]
    assert client.post("/v1/sensors/readings", json=payload).status_code == 200
    after = client.get("/metrics/detailed").json()["sensor"]["confirmed_records"]
    assert after == before + 1


def test_collect_handles_missing_component_without_exposing_error(monkeypatch):
    monkeypatch.setattr(monitor, "json_fetch", lambda *args, **kwargs: {"ok": True})
    monkeypatch.setattr(monitor, "queue_snapshot", lambda: (_ for _ in ()).throw(RuntimeError("SECRET PASSWORD")))
    monkeypatch.setattr(monitor, "db_snapshot", lambda: {"vaccinations": 1})
    result = monitor.collect()
    assert result["errors"]["rabbitmq_m3_queues"] == "RuntimeError"
    assert "SECRET" not in str(result)
    assert result["components"]["cockroachdb"]["vaccinations"] == 1


def test_m3_scope_excludes_old_m2_queues():
    assert len(monitor.M3_QUEUES) == 4
    assert all(queue.startswith("nidh.m3.") for queue in monitor.M3_QUEUES)
