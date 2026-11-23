"""Offline tests for M4 E1 run-scoped reconciliation. Never contact NIDH."""
from __future__ import annotations

import uuid

from integration.reconcile_e1 import analyze, read_run


def id4():
    return str(uuid.uuid4())


def synthetic_run(v_uuid=None):
    rid = v_uuid or id4()
    key = {"sensor_id": "SYN-SENSOR-0001", "facility_id": "F0001",
           "ts": "2026-11-23T07:00:00+00:00", "temp_c": 4.2}
    return {
        "config": {"child_offset": 100000, "planned_vaccinations": 1, "k": 20},
        "sent": [{"record_id": rid}],
        "ack": [{"record_id": rid, "ack_stage": "rabbitmq_quorum_publisher_confirm"}],
        "sensor_sent": [{"index": 0, "reading": key}],
        "sensor_ack": [{"index": 0, "sensor_id": key["sensor_id"],
                        "reading_ts": key["ts"], "ack_stage": "rabbitmq_sensor_quorum_publisher_confirm"}],
    }


def test_reconciled_run_passes():
    from datetime import datetime
    run = synthetic_run()
    rid = run["ack"][0]["record_id"]
    row = (uuid.UUID(rid), "accepted", uuid.uuid4(), "SYN-0000100000", "BCG", 1)
    sensor = [("SYN-SENSOR-0001", datetime.fromisoformat("2026-11-23T07:00:00+00:00"))]
    output = analyze(run, [row], sensor, [(uuid.UUID(rid),)])
    assert output["passed_run_scoped"] is True
    assert not any(output["issues"].values())
    assert output["global_annex_c_proven"] is False


def test_missing_receipt_and_sensor_detected():
    output = analyze(synthetic_run(), [], [], [])
    assert not output["passed_run_scoped"]
    assert output["issues"]["vaccination_lost_acked_uuids"] == 1
    assert output["issues"]["sensor_lost_acked_keys"] == 1


def test_unattributed_child_range_detected():
    from datetime import datetime
    run = synthetic_run()
    rid = run["ack"][0]["record_id"]
    row = (uuid.UUID(rid), "accepted", uuid.uuid4(), "SYN-0000100000", "BCG", 1)
    sensor = [("SYN-SENSOR-0001", datetime.fromisoformat("2026-11-23T07:00:00+00:00"))]
    output = analyze(run, [row], sensor, [(uuid.UUID(rid),), (uuid.uuid4(),)])
    assert output["issues"]["unattributed_receipts_in_child_range"] == 1
    assert not output["passed_run_scoped"]


def test_manifest_required(tmp_path):
    try:
        read_run(tmp_path)
    except ValueError as exc:
        assert "Missing required evidence file" in str(exc)
    else:
        raise AssertionError("Missing manifest should fail")
