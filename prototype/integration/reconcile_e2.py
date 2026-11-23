"""Read-only run-scoped E2 vaccination reconciliation, after M3 queues drain.

Uses the proven E1 receipt/canonical-dose checks, but adapts E2's vaccine-only
JSONL events. Never asserts global Annex C. Never overwrites evidence.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

import psycopg

from integration.reconcile_e1 import VACCINE_ACK, analyze, load_from_db, read_events
from monitoring.snapshot import DB_URL, queue_snapshot


def read_e2_run(path: Path) -> tuple[dict, dict]:
    manifest = read_events(path / "manifest.jsonl", "child_offset")
    summaries = read_events(path / "summary.jsonl", "vaccination_acked")
    if len(manifest) != 1 or len(summaries) != 1:
        raise ValueError("Expected exactly one E2 manifest and one completed summary")
    config, summary = manifest[0], summaries[0]
    if config.get("k") != 20 or not str(config.get("experiment", "")).startswith("E2"):
        raise ValueError("Not an E2 k=20 run")
    if config.get("phase") not in ("campaign", "stress2", "stress3"):
        raise ValueError("Unexpected E2 phase")
    sent = read_events(path / "sent.jsonl", "record_id")
    ack = read_events(path / "ack.jsonl", "record_id")
    for events in (sent, ack):
        for event in events:
            uid = uuid.UUID(event["record_id"])
            if uid.version != 4:
                raise ValueError("Non-UUIDv4 record_id in E2 evidence")
            event["record_id"] = str(uid)
    if any(x.get("ack_stage") != VACCINE_ACK for x in ack):
        raise ValueError("Invalid publisher confirmation stage in ACK evidence")
    if len({x["record_id"] for x in ack}) != summary["vaccination_acked"]:
        raise ValueError("Summary ACK count does not match unique ACK records")
    if len(sent) != summary["scheduled_vaccinations"]:
        raise ValueError("Summary scheduled record count does not match sent events")
    if len(ack) + summary["vaccination_unconfirmed"] != len(sent):
        raise ValueError("ACK/unconfirmed accounting inconsistent with sent events")
    if int(config["planned_vaccinations"]) < len(sent):
        raise ValueError("More sent events than planned vaccinations")
    run = {
        "config": config, "sent": sent, "ack": ack,
        "sensor_sent": [], "sensor_ack": [],
    }
    return run, summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only run-scoped E2 reconciliation")
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    base = Path("evidence/raw").resolve()
    if not args.run.resolve().is_relative_to(base):
        parser.error("Run must be inside evidence/raw")
    target = args.out or args.run / "reconciliation.json"
    if not target.resolve().is_relative_to(base):
        parser.error("Reconciliation must remain in evidence/raw")
    if target.exists():
        parser.error("Refusing to overwrite existing reconciliation evidence")
    try:
        run, summary = read_e2_run(args.run)
        queues = queue_snapshot()
        if any(q["total"] != 0 for q in queues.values()):
            print(json.dumps({"queue_drained": False, "queues": queues}, indent=2))
            print("NOT READY: drain all four M3 queues first", file=sys.stderr)
            return 2
        with psycopg.connect(os.getenv("NIDH_DB_URL", DB_URL), connect_timeout=10) as conn:
            v, sensors, attributed = load_from_db(conn, run)
        report = analyze(run, v, [], attributed)
        report.update({
            "run": str(args.run), "experiment": "E2",
            "phase": run["config"]["phase"],
            "queue_drained": True,
            "queue_totals": {name: q["total"] for name, q in queues.items()},
            "submitted_vaccinations": summary["scheduled_vaccinations"],
            "unconfirmed_vaccinations": summary["vaccination_unconfirmed"],
            "planned_vaccinations": run["config"]["planned_vaccinations"],
            "terminated": summary["termination_reason"],
            "warnings_extra": [
                "E2 checker is run-scoped and does not prove global Annex C Phantom=0.",
                "Unconfirmed HTTP responses are ambiguous, not automatically lost records.",
                "A partial/stopped phase must not be described as a completed Annex A phase.",
                "The queue-drained check is point-in-time and presumes no concurrent E2 producer.",
            ],
        })
        # Presence of unconfirmed events or safety stop prevents a 'complete E2' claim,
        # but not a separate integrity PASS over records definitely ACKed.
        report["phase_completed_as_planned"] = (
            summary["termination_reason"] == "completed"
            and summary["scheduled_vaccinations"] == run["config"]["planned_vaccinations"]
            and summary["vaccination_unconfirmed"] == 0
        )
        with target.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
        print(json.dumps(report, indent=2, sort_keys=True))
        print(f"Read-only reconciliation evidence: {target}")
        return 0 if report["passed_run_scoped"] else 2
    except (OSError, ValueError, KeyError, TypeError, RuntimeError,
            json.JSONDecodeError, psycopg.Error) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
