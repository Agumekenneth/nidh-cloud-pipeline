"""Offline E2 reconciliation tests; no broker or database calls."""
from __future__ import annotations

import json
import uuid

import pytest

from integration.reconcile_e2 import read_e2_run
from integration.reconcile_e1 import analyze, VACCINE_ACK


def fixture_run(tmp_path, *, acked=True):
    run = tmp_path / "run"
    run.mkdir()
    rid = str(uuid.uuid4())
    manifest = {"experiment": "E2-rehearsal-not-scored", "k": 20, "phase": "campaign",
                "child_offset": 800000, "planned_vaccinations": 1}
    summary = {"vaccination_acked": int(acked), "vaccination_unconfirmed": int(not acked),
               "scheduled_vaccinations": 1, "termination_reason": "completed"}
    (run / "manifest.jsonl").write_text(json.dumps(manifest) + "\n")
    (run / "summary.jsonl").write_text(json.dumps(summary) + "\n")
    (run / "sent.jsonl").write_text(json.dumps({"record_id": rid, "attempt": 1}) + "\n")
    (run / "ack.jsonl").write_text(
        (json.dumps({"record_id": rid, "ack_stage": VACCINE_ACK}) + "\n") if acked else ""
    )
    return run, rid


def test_e2_fixture_read_and_analyze(tmp_path):
    path, rid = fixture_run(tmp_path)
    run, summary = read_e2_run(path)
    assert summary["vaccination_acked"] == 1
    report = analyze(run, [(uuid.UUID(rid), "accepted", uuid.uuid4(),
                            "SYN-0000800000", "V", 1)], [], [(uuid.UUID(rid),)])
    assert report["passed_run_scoped"]
    assert not report["global_annex_c_proven"]


def test_e2_ack_missing_in_database_is_reported(tmp_path):
    path, _ = fixture_run(tmp_path)
    run, _ = read_e2_run(path)
    report = analyze(run, [], [], [])
    assert not report["passed_run_scoped"]
    assert report["issues"]["vaccination_lost_acked_uuids"] == 1


def test_e2_rejects_wrong_stage(tmp_path):
    path, _ = fixture_run(tmp_path)
    (path / "ack.jsonl").write_text(
        json.dumps({"record_id": str(uuid.uuid4()), "ack_stage": "sql_commit"}) + "\n"
    )
    with pytest.raises(ValueError):
        read_e2_run(path)


def test_e2_unconfirmed_not_automatically_lost(tmp_path):
    path, _ = fixture_run(tmp_path, acked=False)
    run, _ = read_e2_run(path)
    report = analyze(run, [], [], [])
    assert report["passed_run_scoped"]
    assert report["counts"]["vaccination_ack_unique"] == 0


def test_e2_rejects_inconsistent_counts(tmp_path):
    path, _ = fixture_run(tmp_path)
    (path / "summary.jsonl").write_text(
        json.dumps({"vaccination_acked": 2, "vaccination_unconfirmed": 0,
                    "scheduled_vaccinations": 1, "termination_reason": "completed"}) + "\n"
    )
    with pytest.raises(ValueError):
        read_e2_run(path)
