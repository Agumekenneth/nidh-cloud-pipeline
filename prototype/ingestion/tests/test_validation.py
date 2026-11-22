"""Offline validation unit tests: no broker connection needed."""
import uuid
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from ingestion.app import app


client = TestClient(app)


def valid_record():
    return {
        "record_id": str(uuid.uuid4()),
        "child_id": "SYN-0000000001",
        "facility_id": "F0001",
        "district_id": "D001",
        "vaccine_code": "BCG",
        "dose_no": 1,
        "batch_no": "SYN-BATCH-001",
        "device_id": "SYN-DEVICE-001",
        "administered_at": datetime.now(timezone.utc).isoformat(),
        "device_ts": datetime.now(timezone.utc).isoformat(),
        "synthetic": True,
    }


def test_health_is_liveness_only():
    assert client.get("/health").json()["status"] == "alive"


def test_reject_real_child_identifier():
    record = valid_record()
    record["child_id"] = "REALCHILD"
    assert client.post("/v1/vaccinations/batch", json={"records": [record]}).status_code == 422


def test_reject_v1_uuid():
    record = valid_record()
    record["record_id"] = str(uuid.uuid1())
    assert client.post("/v1/vaccinations/batch", json={"records": [record]}).status_code == 422


def test_reject_duplicate_record_ids_in_batch():
    record = valid_record()
    assert client.post("/v1/vaccinations/batch", json={"records": [record, record]}).status_code == 422


def test_reject_missing_timezone():
    record = valid_record()
    record["device_ts"] = "2026-11-22T12:00:00"
    assert client.post("/v1/vaccinations/batch", json={"records": [record]}).status_code == 422
