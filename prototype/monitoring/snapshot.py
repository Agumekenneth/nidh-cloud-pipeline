"""Read-only local M3 monitoring snapshot (API, RabbitMQ, CockroachDB).

Use only with the student's synthetic localhost stack. Query only M3 queues,
never purge or consume. Snapshot is written exclusively to evidence/raw/.
RabbitMQ credentials are read from env; never printed or persisted.

A single snapshot is descriptive, not E1-E6 or percentile load evidence.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import psycopg

M3_QUEUES = (
    "nidh.m3.vaccination.p0",
    "nidh.m3.vaccination.p1",
    "nidh.m3.vaccination.p2",
    "nidh.m3.sensor.readings",
)
API_METRICS = "http://127.0.0.1:8000/metrics/detailed"
MANAGEMENT_BASE = "http://127.0.0.1:15682/api"
DB_URL = "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable"


def json_fetch(url: str, authorization: str | None = None) -> dict:
    headers = {"Accept": "application/json"}
    if authorization:
        headers["Authorization"] = authorization
    with urlopen(Request(url, headers=headers), timeout=8) as response:
        data = json.load(response)
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    return data


def queue_snapshot() -> dict:
    user, password = os.getenv("NIDH_RMQ_USER"), os.getenv("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("Missing NIDH_RMQ_USER and NIDH_RMQ_PASSWORD")
    auth = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()
    out = {}
    for queue in M3_QUEUES:
        url = (
            MANAGEMENT_BASE + "/queues/" + quote("/", safe="") +
            "/" + quote(queue, safe="")
        )
        data = json_fetch(url, authorization=auth)
        out[queue] = {
            "ready": int(data["messages_ready"]),
            "unacknowledged": int(data["messages_unacknowledged"]),
            "total": int(data["messages"]),
            "type": str(data.get("type", "unknown")),
            "state": str(data.get("state", "unknown")),
        }
    return out


def db_snapshot() -> dict:
    queries = {
        "vaccinations": "SELECT count(*) FROM nidh_m3.public.vaccinations",
        "submission_receipts": "SELECT count(*) FROM nidh_m3.public.submission_receipts",
        "record_id_conflicts": "SELECT count(*) FROM nidh_m3.public.record_id_conflicts",
        "rejected_messages": "SELECT count(*) FROM nidh_m3.public.rejected_messages",
        "sensor_readings": "SELECT count(*) FROM nidh_m3.public.sensor_readings",
        "mock_sms_alerts": "SELECT count(*) FROM nidh_m3.public.mock_sms_alerts",
        "read_audit": "SELECT count(*) FROM nidh_m3.public.read_audit",
    }
    # On a busy CockroachDB cluster, grouping seven SELECTs into one implicit
    # SERIALIZABLE transaction can produce SQLSTATE 40001. Autocommit makes
    # each read an independent, read-only statement; retry only that statement
    # if CockroachDB asks for a serialization retry. These seven counters are
    # NOT an atomic point-in-time database snapshot.
    out = {}
    with psycopg.connect(
        os.getenv("NIDH_DB_URL", DB_URL), connect_timeout=8, autocommit=True
    ) as connection:
        with connection.cursor() as cursor:
            for key, query in queries.items():
                for attempt in range(4):
                    try:
                        cursor.execute(query)
                        out[key] = int(cursor.fetchone()[0])
                        break
                    except psycopg.errors.SerializationFailure:
                        if attempt == 3:
                            raise
                        time.sleep(0.05 * (2 ** attempt))
    return out


def collect() -> dict:
    result = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "nidh_m3_local_synthetic_only",
        "limitations": (
            "Point-in-time snapshot; API counters are process-local and reset on restart. "
            "ACK p95/p99 from any small sample is not a sustained-load percentile. "
            "Database totals include prior synthetic runs and each SQL counter uses an independent read. "
            "RabbitMQ queue depth is not a proof of end-to-end data correctness."
        ),
        "components": {},
        "errors": {},
    }
    sources = {
        "api": lambda: json_fetch(API_METRICS),
        "rabbitmq_m3_queues": queue_snapshot,
        "cockroachdb": db_snapshot,
    }
    for key, func in sources.items():
        try:
            result["components"][key] = func()
        except (OSError, ValueError, RuntimeError, KeyError, psycopg.Error, HTTPError, URLError) as exc:
            # Never emit connection exception string: may contain DSN/user info.
            result["errors"][key] = type(exc).__name__
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Snapshot M3 localhost monitoring counters")
    parser.add_argument(
        "--out", type=Path,
        default=Path("evidence/raw") / f"m3-monitor-{uuid.uuid4().hex[:12]}.json",
    )
    args = parser.parse_args()
    if args.out.exists():
        print("FAIL: refusing to overwrite an existing monitoring snapshot", file=sys.stderr)
        return 1
    if args.out.suffix != ".json":
        parser.error("--out must be a new JSON filename")
    if args.out.resolve().is_relative_to(Path.cwd().resolve() / "evidence/raw") is False:
        parser.error("Monitoring snapshots must stay inside evidence/raw/")
    result = collect()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    print(f"Saved read-only monitoring snapshot to: {args.out}")
    if result["errors"]:
        print("WARNING: one or more components could not be measured; inspect service status.")
        return 1
    print("PASS: captured API, all four M3 RabbitMQ queues, and CockroachDB totals")
    return 0


if __name__ == "__main__":
    sys.exit(main())
