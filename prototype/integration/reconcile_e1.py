"""M4 E1 run-scoped reconciliation (read-only): queues, vaccine UUIDs, sensor keys.

Requires a completed E1 evidence directory and four empty M3 queues.
WARNING: a shared, historically populated database cannot prove GLOBAL
Annex C 'Phantom=0' unless ALL historical sent logs are incorporated.
This checker distinguishes observed run-scoped unattributed receipts.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from collections import Counter
from pathlib import Path

import psycopg

from monitoring.snapshot import DB_URL, M3_QUEUES, queue_snapshot

VACCINE_ACK = "rabbitmq_quorum_publisher_confirm"
SENSOR_ACK = "rabbitmq_sensor_quorum_publisher_confirm"


def read_events(path: Path, key: str) -> list[dict]:
    if not path.is_file():
        raise ValueError(f"Missing required evidence file: {path.name}")
    events = []
    with path.open(encoding="utf-8") as source:
        for number, line in enumerate(source, 1):
            value = json.loads(line)
            if not isinstance(value, dict) or key not in value:
                raise ValueError(f"Invalid {path.name} event at line {number}")
            events.append(value)
    return events


def read_run(path: Path) -> dict:
    manifest = read_events(path / "manifest.jsonl", "child_offset")
    if len(manifest) != 1:
        raise ValueError("Expected exactly one E1 manifest")
    config = manifest[0]
    if config.get("k") != 20:
        raise ValueError("Unexpected scale divisor")
    sent = read_events(path / "sent.jsonl", "record_id")
    ack = read_events(path / "ack.jsonl", "record_id")
    ssent = read_events(path / "sensor_sent.jsonl", "reading")
    sack = read_events(path / "sensor_ack.jsonl", "sensor_id")
    for name, events in (("sent", sent), ("ack", ack)):
        for event in events:
            value = uuid.UUID(event["record_id"])
            if value.version != 4:
                raise ValueError(f"Non-v4 UUID in {name}")
            event["record_id"] = str(value)
    if any(event.get("ack_stage") != VACCINE_ACK for event in ack):
        raise ValueError("Incorrect vaccination ACK stage")
    if any(event.get("ack_stage") != SENSOR_ACK for event in sack):
        raise ValueError("Incorrect sensor ACK stage")
    for item in ssent:
        reading = item["reading"]
        if not isinstance(reading, dict) or not all(
            field in reading for field in ("sensor_id", "ts", "facility_id", "temp_c")
        ):
            raise ValueError("Malformed sensor sent event")
    return {"config": config, "sent": sent, "ack": ack,
            "sensor_sent": ssent, "sensor_ack": sack}


def sensor_key(reading: dict) -> tuple[str, str]:
    return reading["sensor_id"], reading["ts"]


def analyze(run: dict, vaccine_rows: list[tuple], sensor_rows: list[tuple],
            attributed_rows: list[tuple]) -> dict:
    sent_ids = {e["record_id"] for e in run["sent"]}
    ack_ids = {e["record_id"] for e in run["ack"]}
    dup_sent = len(run["sent"]) - len(sent_ids)
    dup_ack = len(run["ack"]) - len(ack_ids)
    db = {str(row[0]): row for row in vaccine_rows}
    db_ids = set(db)
    lost = ack_ids - db_ids
    invalid = {
        rid for rid, row in db.items()
        if row[1] not in ("accepted", "duplicate") or row[2] is None
    }
    # Compare dose links for logical uniqueness, not duplicate receipts.
    canonical = {}
    for rid, row in db.items():
        if row[2] is None:
            continue
        logical = (row[3], row[4], row[5])
        canonical.setdefault(logical, set()).add(str(row[2]))
    logical_dupes = sum(len(x) > 1 for x in canonical.values())
    # Supplemental run-range attribution: a DB receipt for a child in this
    # run's synthetic child-id range but absent from sent.jsonl is suspicious.
    # Other experiments may still have used that range, so NOT global Phantom.
    unattributed_ids = {str(row[0]) for row in attributed_rows} - sent_ids
    sent_sensor = {sensor_key(e["reading"]) for e in run["sensor_sent"]}
    ack_sensor = {(e["sensor_id"], e["reading_ts"]) for e in run["sensor_ack"]}
    db_sensor = {(r[0], r[1].isoformat()) for r in sensor_rows}
    # Normalize timestamps to instant-equivalent UTC through datetime parsing.
    from datetime import datetime, timezone
    def normalized(key):
        name, ts = key
        return (name, datetime.fromisoformat(ts.replace("Z", "+00:00"))
                .astimezone(timezone.utc).isoformat())
    ss = {normalized(x) for x in sent_sensor}
    sa = {normalized(x) for x in ack_sensor}
    sd = {normalized(x) for x in db_sensor}
    missing_sensor = sa - sd
    issues = {
        "vaccination_lost_acked_uuids": len(lost),
        "vaccination_invalid_or_unlinked_receipts": len(invalid),
        "vaccination_logical_duplicate_canonical_doses": logical_dupes,
        "vaccination_acks_not_sent": len(ack_ids - sent_ids),
        "vaccination_duplicate_ack_events": dup_ack,
        "sensor_lost_acked_keys": len(missing_sensor),
        "sensor_acks_not_sent": len(sa - ss),
        "sensor_duplicate_ack_events": len(run["sensor_ack"]) - len(sa),
        "unattributed_receipts_in_child_range": len(unattributed_ids),
    }
    return {
        "counts": {
            "vaccination_sent_unique": len(sent_ids),
            "vaccination_sent_events": len(run["sent"]),
            "vaccination_ack_unique": len(ack_ids),
            "vaccination_db_receipts_for_ack": len(db_ids),
            "vaccination_ack_outcomes": dict(Counter(db[rid][1] for rid in ack_ids & db_ids)),
            "sensor_sent_unique": len(ss),
            "sensor_ack_unique": len(sa),
            "sensor_db_records_for_ack": len(sd),
        },
        "issues": issues,
        "warnings": [
            "Only the shared database's run child-index range was checked for unattributed receipts.",
            "Global Annex C Phantom=0 needs every historical run's sent UUIDs or an isolated data scope.",
            "This check does not replace D1 20 hard-kill trials or E4-E6 evaluation.",
            f"Vaccination sent repeated-attempt events: {dup_sent}.",
        ],
        "passed_run_scoped": all(value == 0 for value in issues.values()),
        "global_annex_c_proven": False,
    }


def load_from_db(connection, run: dict) -> tuple[list[tuple], list[tuple], list[tuple]]:
    ack_ids = sorted({uuid.UUID(e["record_id"]) for e in run["ack"]})
    vaccine_rows: list[tuple] = []
    sensors: list[tuple] = []
    with connection.cursor() as cur:
        for start in range(0, len(ack_ids), 800):
            subset = ack_ids[start:start + 800]
            cur.execute("""
                SELECT r.record_id, r.outcome, r.dose_id,
                       v.child_id, v.vaccine_code, v.dose_no
                FROM nidh_m3.public.submission_receipts r
                LEFT JOIN nidh_m3.public.vaccinations v ON v.dose_id = r.dose_id
                WHERE r.record_id = ANY(%s)
            """, (subset,))
            vaccine_rows.extend(cur.fetchall())
        keys = {(x["sensor_id"], x["reading_ts"]) for x in run["sensor_ack"]}
        for sensor_id, stamp in sorted(keys):
            cur.execute("""
                SELECT sensor_id, ts FROM nidh_m3.public.sensor_readings
                WHERE sensor_id = %s AND ts = %s::TIMESTAMPTZ
            """, (sensor_id, stamp))
            sensors.extend(cur.fetchall())
        lo = int(run["config"]["child_offset"])
        hi = lo + int(run["config"]["planned_vaccinations"]) - 1
        if lo < 0 or hi > 999999:
            raise ValueError("Invalid synthetic child range in manifest")
        cur.execute("""
            SELECT r.record_id
            FROM nidh_m3.public.submission_receipts r
            JOIN nidh_m3.public.vaccinations v ON v.dose_id=r.dose_id
            WHERE v.child_id BETWEEN %s AND %s
        """, (f"SYN-{lo:010d}", f"SYN-{hi:010d}"))
        attributed = cur.fetchall()
    return vaccine_rows, sensors, attributed


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only Annex C scoped E1 reconciliation")
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    base = Path("evidence/raw").resolve()
    if not args.run.resolve().is_relative_to(base):
        parser.error("--run must refer to existing evidence/raw directory")
    out = args.out or args.run / "reconciliation.json"
    if not out.resolve().is_relative_to(base):
        parser.error("Output must remain inside evidence/raw")
    if out.exists():
        parser.error("Refusing to overwrite reconciliation evidence")
    try:
        run = read_run(args.run)
        queues = queue_snapshot()
        drained = all(q["total"] == q["ready"] == q["unacknowledged"] == 0
                      for q in queues.values())
        if not drained:
            print(json.dumps({"queue_drained": False, "queues": queues}, indent=2))
            print("NOT READY: do not reconcile until all four queues drain.", file=sys.stderr)
            return 2
        with psycopg.connect(os.getenv("NIDH_DB_URL", DB_URL), connect_timeout=10) as conn:
            v, s, a = load_from_db(conn, run)
        report = analyze(run, v, s, a)
        report["queue_drained"] = True
        report["queue_totals"] = {name: q["total"] for name, q in queues.items()}
        report["run"] = str(args.run)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
        print(json.dumps(report, indent=2, sort_keys=True))
        print(f"Read-only reconciliation evidence: {out}")
        return 0 if report["passed_run_scoped"] else 2
    except (OSError, KeyError, TypeError, ValueError, psycopg.Error,
            json.JSONDecodeError, RuntimeError) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
