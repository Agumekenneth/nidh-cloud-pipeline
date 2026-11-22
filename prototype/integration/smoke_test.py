"""Controlled M3 end-to-end smoke test (synthetic data only).

Requires:
  1. M3 RabbitMQ exchange/queues exist; all three RabbitMQ + three CockroachDB
     Docker containers are running.
  2. Worker started in a separate terminal.
  3. Ingestion API started on http://127.0.0.1:8000.

From repo root:
  PYTHONPATH=prototype python prototype/integration/smoke_test.py

Publishes:
  A) one new synthetic dose and submission UUID
  B) the exact same UUID with identical payload (client retry)
  C) a second UUID for the same logical dose (controlled duplicate)

The database must contain exactly one canonical vaccination, two receipts
(accepted + duplicate), and no conflicting-UUID audit rows for this child.
The replay should reuse the existing receipt; it must not insert another row.

IMPORTANT: HTTP ACK is broker publisher-confirm only; this script separately
polls CockroachDB to prove durable processing occurred later.
"""
from __future__ import annotations

import os
import secrets
import sys
import time
import uuid
from datetime import datetime, timezone

import httpx
import psycopg

API = os.getenv("NIDH_API_URL", "http://127.0.0.1:8000").rstrip("/")
DB_URL = os.getenv(
    "NIDH_DB_URL",
    "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable",
)


def print_failure(message: str) -> int:
    print(f"FAIL: {message}", file=sys.stderr)
    return 1


def query_results(child_id: str, receipt_ids: tuple[uuid.UUID, uuid.UUID]):
    """Read outcomes in one snapshot/transaction."""
    with psycopg.connect(DB_URL, connect_timeout=8) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT dose_id, first_record_id
                   FROM nidh_m3.public.vaccinations
                   WHERE child_id = %s AND vaccine_code = 'BCG' AND dose_no = 1""",
                (child_id,),
            )
            doses = cur.fetchall()

            cur.execute(
                """SELECT record_id, outcome, dose_id
                   FROM nidh_m3.public.submission_receipts
                   WHERE record_id IN (%s, %s) ORDER BY record_id""",
                receipt_ids,
            )
            receipts = cur.fetchall()

            cur.execute(
                """SELECT count(*)
                   FROM nidh_m3.public.record_id_conflicts
                   WHERE record_id IN (%s, %s)""",
                receipt_ids,
            )
            conflicts = cur.fetchone()[0]
            return doses, receipts, conflicts


def main() -> int:
    now = datetime.now(timezone.utc).isoformat()
    # Use a unique synthetic child every run to avoid mixing evidence.
    child_id = f"SYN-{secrets.randbelow(10**10):010d}"
    first_id, second_id = uuid.uuid4(), uuid.uuid4()

    first = {
        "record_id": str(first_id),
        "child_id": child_id,
        "facility_id": "F0001",
        "district_id": "D001",
        "vaccine_code": "BCG",
        "dose_no": 1,
        "batch_no": f"SYN-M3-SMOKE-{secrets.token_hex(4)}",
        "device_id": "SYN-M3-DEVICE-1",
        "administered_at": now,
        "device_ts": now,
        "synthetic": True,
    }
    second = dict(first, record_id=str(second_id))
    print(f"Unique synthetic child: {child_id}")
    print(f"First record UUID: {first_id}")
    print(f"Second record UUID: {second_id}")

    events = (
        ("initial vaccination", first),
        ("same-UUID retry", first),
        ("second UUID for same logical dose", second),
    )

    try:
        with httpx.Client(timeout=30) as client:
            health = client.get(API + "/health")
            health.raise_for_status()
            if health.json().get("status") != "alive":
                return print_failure("Ingestion /health did not return alive")
            print("PASS: FastAPI /health reachable")

            for description, record in events:
                response = client.post(
                    API + "/v1/vaccinations/batch",
                    json={"records": [record]},
                )
                if response.status_code != 200:
                    return print_failure(
                        f"{description}: expected HTTP 200, got "
                        f"{response.status_code} {response.text[:350]}"
                    )
                data = response.json()
                if (
                    data.get("ack_stage") != "rabbitmq_quorum_publisher_confirm"
                    or data.get("confirmed_records") != 1
                    or data.get("record_ids") != [record["record_id"]]
                ):
                    return print_failure(
                        f"{description}: unexpected ACK payload {data!r}"
                    )
                print(
                    f"PASS: RabbitMQ quorum publisher confirm — {description}; "
                    f"ACK elapsed {data.get('elapsed_ms')} ms"
                )
    except httpx.HTTPError as exc:
        return print_failure(
            f"Cannot publish to FastAPI at {API}: {type(exc).__name__}: {exc}"
        )

    print("Waiting for consumer to commit receipts in CockroachDB...")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            doses, receipts, conflicts = query_results(
                child_id, (first_id, second_id)
            )
        except psycopg.Error as exc:
            return print_failure(
                f"CockroachDB query failed: {type(exc).__name__}: {exc}"
            )

        if len(doses) == 1 and len(receipts) == 2:
            break
        time.sleep(0.5)
    else:
        return print_failure(
            f"Worker did not complete within 30 seconds: "
            f"canonical_doses={len(doses)}, receipts={len(receipts)}. "
            "Check worker terminal logs; do not delete broker queues."
        )

    # Exactly one canonical dose and exactly one receipt for each unique UUID.
    outcomes = {receipt_id: outcome for receipt_id, outcome, _ in receipts}
    if outcomes != {first_id: "accepted", second_id: "duplicate"}:
        return print_failure(f"Unexpected receipt outcomes: {outcomes}")
    if conflicts != 0:
        return print_failure(f"Unexpected reused-UUID conflicts: {conflicts}")
    canonical_id = doses[0][0]
    if any(row[2] != canonical_id for row in receipts):
        return print_failure("Receipts do not reference the canonical dose")
    if doses[0][1] != first_id:
        return print_failure("Canonical dose first UUID does not match initial submission")

    print("PASS: canonical vaccinations = 1")
    print("PASS: distinct submission receipts = 2 (accepted=1, duplicate=1)")
    print("PASS: replay UUID produced no extra receipt")
    print("PASS: both receipts reference the single canonical dose")
    print("PASS: conflicting-UUID audit rows = 0")
    print("PASS: M3 API -> RabbitMQ quorum -> worker -> CockroachDB smoke test")
    print("LIMIT: this is a sequential integration smoke test, not E1–E6 or D1.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
