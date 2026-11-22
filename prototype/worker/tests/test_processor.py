"""Unit tests for M3 worker validation and replay fingerprinting.

Pure unit tests: do not connect to RabbitMQ or CockroachDB.
"""
import json
import uuid
from datetime import datetime, timezone

import pytest

from worker.processor import PermanentProcessingError, fingerprint, parse_record


def sample():
    now = datetime.now(timezone.utc).isoformat()
    return {
        "record_id": str(uuid.uuid4()),
        "child_id": "SYN-0000000101",
        "facility_id": "F0010",
        "district_id": "D001",
        "vaccine_code": "BCG",
        "dose_no": 1,
        "batch_no": "SYN-BATCH-M3-A",
        "device_id": "SYN-DEVICE-M3-A",
        "administered_at": now,
        "device_ts": now,
        "synthetic": True,
        "server_received_at": now,
    }


def test_parse_synthetic_valid_record():
    value = sample()
    record, parsed = parse_record(json.dumps(value).encode())
    assert str(record.record_id) == value["record_id"]
    assert parsed["synthetic"] is True


def test_changed_delivery_timestamp_does_not_alter_immutable_hash():
    original = sample()
    resent = dict(original, server_received_at="2026-11-22T16:00:00+00:00")
    assert fingerprint(original) == fingerprint(resent)


def test_modified_vaccine_changes_hash():
    original = sample()
    changed = dict(original, vaccine_code="OPV")
    assert fingerprint(original) != fingerprint(changed)


def test_reject_non_synthetic_record():
    payload = sample()
    payload["child_id"] = "REAL-1"
    with pytest.raises(PermanentProcessingError):
        parse_record(json.dumps(payload).encode())


def test_reject_invalid_json():
    with pytest.raises(PermanentProcessingError):
        parse_record(b"{not json")


def test_reject_unexpected_field_despite_ingestion_metadata():
    record = sample()
    record["unexpected_client_field"] = "not permitted"
    with pytest.raises(PermanentProcessingError):
        parse_record(json.dumps(record).encode())
