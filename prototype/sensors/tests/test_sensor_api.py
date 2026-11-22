"""Unit tests: no RabbitMQ or database needed."""
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from ingestion.app import app
from sensors.api import SensorReading
from sensors.worker import assumed_range

client = TestClient(app)


def reading(temp=5.0):
    return {
        "sensor_id": "SYN-SENSOR-0001",
        "facility_id": "F0001",
        "ts": datetime.now(timezone.utc).isoformat(),
        "temp_c": temp,
    }


def test_sensor_valid_json_reaches_publisher(monkeypatch):
    from sensors import api
    monkeypatch.setattr(api, "publish_sensor", lambda value: 3.25)
    r = client.post("/v1/sensors/readings", json=reading())
    assert r.status_code == 200, r.text
    assert r.json()["ack_stage"] == "rabbitmq_sensor_quorum_publisher_confirm"


def test_reject_unknown_sensor():
    value = reading()
    value["sensor_id"] = "REAL-SENSOR"
    assert client.post("/v1/sensors/readings", json=value).status_code == 422


def test_reject_missing_timezone():
    value = reading()
    value["ts"] = "2026-11-22T15:00:00"
    assert client.post("/v1/sensors/readings", json=value).status_code == 422


def test_reject_excess_temperature():
    assert client.post("/v1/sensors/readings", json=reading(101)).status_code == 422


def test_reject_extra_field():
    value = reading()
    value["phone"] = "not allowed"
    assert client.post("/v1/sensors/readings", json=value).status_code == 422


def test_assumed_range_default(monkeypatch):
    monkeypatch.delenv("NIDH_SENSOR_MIN_C", raising=False)
    monkeypatch.delenv("NIDH_SENSOR_MAX_C", raising=False)
    assert assumed_range() == (2.0, 8.0)
