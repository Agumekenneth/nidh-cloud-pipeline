"""Annex C D1: 20 synthetic acknowledged-ingress-node kill trials."""

import argparse
import json
import os
import random
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx
import psycopg

from generator.generate import vaccination
from generator.submit import confirmed_response
from monitoring.snapshot import queue_snapshot

ROOT = Path("evidence/raw/m4-annex-c-d1")
NODE = "nidh-m2-rabbitmq-rmq1-1"
API = "http://127.0.0.1:8000/v1/vaccinations/batch"
DB = os.getenv(
    "NIDH_DB_URL",
    "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable",
)
COUNT = 20
OFFSET = 770000


def now():
    return datetime.now(timezone.utc).isoformat()


def append(name, value):
    path = ROOT / name
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(value, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def command(*args, timeout=180):
    return subprocess.run(
        args, check=True, text=True, capture_output=True,
        timeout=timeout,
    )


def outstanding():
    return sum(q["total"] for q in queue_snapshot().values())


def receipt(record_id):
    with psycopg.connect(DB, connect_timeout=10) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT r.outcome, v.child_id
                FROM nidh_m3.public.submission_receipts r
                JOIN nidh_m3.public.vaccinations v
                  ON v.dose_id = r.dose_id
                WHERE r.record_id = %s
            """, (uuid.UUID(record_id),))
            return cur.fetchone()


def restore():
    """Never deliberately leave the ingress broker stopped."""
    try:
        state = command(
            "docker", "inspect", "-f",
            "{{.State.Running}}", NODE,
            timeout=15,
        ).stdout.strip()

        if state != "true":
            command("docker", "start", NODE, timeout=90)

        append("events.jsonl", {
            "ts": now(), "event": "broker_restored"
        })

    except Exception as exc:
        append("events.jsonl", {
            "ts": now(),
            "event": "restore_error",
            "error_type": type(exc).__name__,
        })
        raise


def recover(record_id, trial):
    deadline = time.monotonic() + 180
    last_start = 0

    while time.monotonic() < deadline:
        elapsed = time.monotonic()

        # Warm-start existing services without recreating volumes.
        if elapsed - last_start >= 15:
            last_start = elapsed
            try:
                command(
                    "bash", "prototype/start_m3.sh", "start",
                    timeout=120,
                )
            except (
                subprocess.CalledProcessError,
                subprocess.TimeoutExpired,
            ):
                time.sleep(3)
                continue

        try:
            row = receipt(record_id)
            pending = outstanding()

            if row and row[0] == "accepted" and pending == 0:
                append("trial_results.jsonl", {
                    "trial": trial,
                    "ts": now(),
                    "record_id": record_id,
                    "receipt_outcome": row[0],
                    "child_id": row[1],
                    "queue_outstanding": pending,
                    "passed": True,
                })
                return

        except (psycopg.Error, OSError):
            pass

        time.sleep(2)

    raise RuntimeError(
        f"Trial {trial}: receipt/recovery not verified"
    )


def final_reconciliation(sent_ids):
    with psycopg.connect(DB, connect_timeout=15) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT r.record_id, r.outcome, r.dose_id,
                       v.child_id, v.vaccine_code, v.dose_no
                FROM nidh_m3.public.submission_receipts r
                JOIN nidh_m3.public.vaccinations v
                  ON v.dose_id = r.dose_id
                WHERE v.child_id >= %s
                  AND v.child_id < %s
            """, (
                f"SYN-{OFFSET:010d}",
                f"SYN-{OFFSET + COUNT:010d}",
            ))
            rows = cur.fetchall()

    found_ids = {str(r[0]) for r in rows}
    logical_keys = {
        (r[3], r[4], r[5]) for r in rows
    }
    canonical_ids = {str(r[2]) for r in rows}

    checks = {
        "acknowledged_loss_zero": sent_ids <= found_ids,
        "phantom_zero": found_ids <= sent_ids,
        "twenty_receipts": len(rows) == COUNT,
        "all_accepted": all(r[1] == "accepted" for r in rows),
        "logical_duplicates_zero":
            len(logical_keys) == len(rows),
        "canonical_doses_unique":
            len(canonical_ids) == len(rows),
        "queues_drained": outstanding() == 0,
    }

    report = {
        "experiment": "Annex C D1",
        "checked_utc": now(),
        "trials": COUNT,
        "acknowledged_ids": len(sent_ids),
        "database_receipts": len(rows),
        "checks": checks,
        "passed": all(checks.values()),
        "limitations": [
            "Hard-kills RabbitMQ ingress rmq1 after client ACK.",
            "Does not establish that rmq1 led each routed quorum queue.",
            "Local Docker nodes share one physical computer.",
            "Phantom check is scoped to the dedicated D1 child range.",
        ],
    }

    path = ROOT / "reconciliation.json"
    with path.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")

    print(json.dumps(report, indent=2))
    return report["passed"]


def execute():
    if ROOT.exists():
        raise RuntimeError(
            "D1 evidence directory already exists; refusing overwrite"
        )

    if outstanding() != 0:
        raise RuntimeError("RabbitMQ queues are not empty")

    with psycopg.connect(DB, connect_timeout=15) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT count(*)
                FROM nidh_m3.public.vaccinations
                WHERE child_id >= %s AND child_id < %s
            """, (
                f"SYN-{OFFSET:010d}",
                f"SYN-{OFFSET + COUNT:010d}",
            ))
            if cur.fetchone()[0] != 0:
                raise RuntimeError("D1 synthetic range is occupied")

    command("bash", "prototype/start_m3.sh", "status")
    ROOT.mkdir(parents=True, exist_ok=False)

    append("manifest.jsonl", {
        "experiment": "Annex C D1",
        "started_utc": now(),
        "trials": COUNT,
        "child_offset": OFFSET,
        "target_node": NODE,
        "ack_boundary": "RabbitMQ quorum publisher confirm",
        "synthetic_only": True,
    })

    acknowledged = set()

    try:
        for trial in range(1, COUNT + 1):
            record = vaccination(
                OFFSET + trial - 1,
                random.Random(20261123 + trial),
                datetime.now(timezone.utc),
                160,
            )
            record_id = record["record_id"]

            append("sent.jsonl", {
                "trial": trial,
                "ts": now(),
                "record_id": record_id,
                "child_id": record["child_id"],
            })

            with httpx.Client(
                timeout=30, trust_env=False
            ) as client:
                response = client.post(
                    API, json={"records": [record]}
                )

            if not confirmed_response(response, [record]):
                raise RuntimeError(
                    f"Trial {trial}: publisher ACK not confirmed"
                )

            ack_mono = time.monotonic_ns()
            append("ack.jsonl", {
                "trial": trial,
                "ts": now(),
                "record_id": record_id,
                "ack_stage":
                    "rabbitmq_quorum_publisher_confirm",
            })
            acknowledged.add(record_id)

            # SIGKILL, not a graceful Docker stop.
            kill_started_ns = time.monotonic_ns()
            append("events.jsonl", {
                "trial": trial,
                "ts": now(),
                "event": "hard_kill_started",
                "ack_to_kill_command_ms": round(
                    (kill_started_ns - ack_mono) / 1e6, 3
                ),
            })

            try:
                command(
                    "docker", "kill", "--signal=SIGKILL",
                    NODE, timeout=30,
                )
                append("events.jsonl", {
                    "trial": trial,
                    "ts": now(),
                    "event": "hard_kill_completed",
                })
            finally:
                restore()

            recover(record_id, trial)
            print(
                f"PASS: D1 trial {trial}/{COUNT}",
                flush=True,
            )

        passed = final_reconciliation(acknowledged)
        print("D1 RESULT:", "PASS" if passed else "FAIL")

        if not passed:
            raise RuntimeError("D1 reconciliation failed")

    finally:
        restore()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()

    if not args.execute:
        print("=== ANNEX C D1 DRY RUN ===")
        print("20 single-record synthetic batches")
        print("Target: RabbitMQ ingress node rmq1")
        print("Hard-kill after positive client ACK")
        print("Restore and reconcile every trial")
        print("Final Lost, Phantom, Duplicate checks")
        print("No operations performed")
        return

    execute()


if __name__ == "__main__":
    main()
