"""Controlled synthetic vaccination submission with append-only sent/ACK evidence.

Not a load generator. Submits an existing JSONL file to localhost only.
Records attempted UUIDs to disk *before* each request and acknowledged UUIDs
only after an HTTP 200 containing the exact submitted UUID set and declared
RabbitMQ quorum publisher-confirm ACK stage.

IMPORTANT ANNEX C LIMITS: a client crash between receiving HTTP 200 and
fsyncing the ACK log can under-record an ACK. Real durability testing must
reconcile after draining the broker; this script does not prove zero loss.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx
from pydantic import ValidationError

from ingestion.app import VaccinationRecord

EXPECTED_ACK = "rabbitmq_quorum_publisher_confirm"
PATH = "/v1/vaccinations/batch"


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def secure_local_endpoint(url: str) -> str:
    """Refuse unintended remote transmissions of even synthetic records."""
    parsed = urlparse(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in ("127.0.0.1", "localhost")
        or parsed.username is not None or parsed.password is not None
        or parsed.query or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise ValueError("Only local http://127.0.0.1:PORT is supported")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Invalid local API port") from exc
    if port is None or not 1 <= port <= 65535:
        raise ValueError("Explicit local API port required")
    return url.rstrip("/") + PATH


def load_records(path: Path, max_records: int = 5000) -> list[dict]:
    """Validate on-disk records before any network transmission."""
    records: list[dict] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8") as source:
        for index, line in enumerate(source, start=1):
            if not line.strip():
                raise ValueError(f"Empty JSONL line {index}")
            if index > max_records:
                raise ValueError(f"Safety cap exceeded: {max_records} records")
            try:
                parsed = json.loads(line)
                if not isinstance(parsed, dict):
                    raise ValueError("Record must be a JSON object")
                valid = VaccinationRecord.model_validate_json(line)
            except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as exc:
                raise ValueError(f"Invalid Annex B vaccination at JSONL line {index}") from exc
            record_id = str(valid.record_id)
            if record_id in seen:
                raise ValueError(f"Duplicate UUID in source file at line {index}")
            seen.add(record_id)
            # Send originally generated JSON fields without changing UUID or timestamps.
            records.append(parsed)
    if not records:
        raise ValueError("JSONL file contains no records")
    return records


def append_events(path: Path, events: list[dict]) -> None:
    """Append-only newline-delimited evidence, fsynced before return."""
    with path.open("a", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event, separators=(",", ":"), sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def expected_ids(batch: list[dict]) -> set[str]:
    return {item["record_id"] for item in batch}


def confirmed_response(response: httpx.Response, batch: list[dict]) -> bool:
    if response.status_code != 200:
        return False
    try:
        result = response.json()
        if not isinstance(result, dict) or result.get("status") != "acknowledged":
            return False
        ids = result.get("record_ids")
        if not isinstance(ids, list) or len(ids) != len(batch):
            return False
        if set(ids) != expected_ids(batch):
            return False
        return (
            result.get("ack_stage") == EXPECTED_ACK
            and result.get("confirmed_records") == len(batch)
        )
    except (ValueError, TypeError):
        return False


def submit_records(
    records: list[dict],
    client: httpx.Client,
    endpoint: str,
    run_dir: Path,
    *,
    batch_size: int = 10,
    attempts: int = 3,
    sleep=time.sleep,
) -> tuple[int, int]:
    """Write logs to an exclusive run directory; never claim missing ACKs."""
    if not 1 <= batch_size <= 500:
        raise ValueError("Batch size must be 1..500")
    if not 1 <= attempts <= 6:
        raise ValueError("Attempts must be 1..6")
    run_dir.mkdir(parents=True, exist_ok=False)
    sent_log, ack_log = run_dir / "sent.jsonl", run_dir / "ack.jsonl"
    run_id = uuid.uuid4().hex
    accepted_records = 0
    confirmed_batches = 0

    for offset in range(0, len(records), batch_size):
        batch = records[offset:offset + batch_size]
        batch_id = uuid.uuid4().hex
        digest = hashlib.sha256(
            json.dumps(batch, separators=(",", ":"), sort_keys=True).encode("utf-8")
        ).hexdigest()
        for attempt in range(1, attempts + 1):
            append_events(sent_log, [
                {
                    "ts": now_utc(), "run_id": run_id, "batch_id": batch_id,
                    "attempt": attempt, "record_id": item["record_id"],
                    "batch_sha256": digest,
                }
                for item in batch
            ])
            try:
                response = client.post(endpoint, json={"records": batch})
            except httpx.RequestError:
                # After timeout it is unknown whether some records published.
                # Reuse the identical batch/UUIDs on retry.
                response = None

            if response is not None and confirmed_response(response, batch):
                append_events(ack_log, [
                    {
                        "ts": now_utc(), "run_id": run_id, "batch_id": batch_id,
                        "record_id": item["record_id"], "attempt": attempt,
                        "ack_stage": EXPECTED_ACK, "batch_sha256": digest,
                    }
                    for item in batch
                ])
                accepted_records += len(batch)
                confirmed_batches += 1
                print(
                    f"PASS: confirmed batch {confirmed_batches}, "
                    f"records={len(batch)}, attempt={attempt}"
                )
                break

            # 2xx with incomplete/mismatched confirmation is never an ACK.
            # 4xx is a permanent payload/client error; stop rather than
            # retrying invalid input into a retry storm.
            if response is not None and 400 <= response.status_code < 500:
                raise RuntimeError(
                    f"Batch {batch_id}: HTTP {response.status_code}; "
                    "no ACK logged; check API validation"
                )
            if response is not None and response.status_code == 200:
                raise RuntimeError(
                    f"Batch {batch_id}: ambiguous/mismatched HTTP success; "
                    "no ACK logged"
                )
            if attempt == attempts:
                raise RuntimeError(
                    f"Batch {batch_id}: no positive publisher confirmation "
                    f"after {attempts} attempts; inspect logs and retry SAME UUIDs"
                )
            sleep(min(0.2 * (2 ** (attempt - 1)) + random.uniform(0.0, 0.1), 2.0))
    return accepted_records, confirmed_batches


def main() -> int:
    parser = argparse.ArgumentParser(description="Send Annex B vaccinations with sent/ACK logs")
    parser.add_argument("--input", type=Path, default=Path("data/generated/vaccinations.jsonl"))
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--out", type=Path, default=Path("evidence/raw") / f"m3-submission-{uuid.uuid4().hex[:12]}")
    args = parser.parse_args()
    try:
        endpoint = secure_local_endpoint(args.api)
        records = load_records(args.input)
        if not 1 <= args.batch_size <= 500 or not 1 <= args.attempts <= 6:
            raise ValueError("Batch size must be 1..500; attempts 1..6")
        with httpx.Client(timeout=25, trust_env=False) as client:
            accepted, batches = submit_records(
                records, client, endpoint, args.out,
                batch_size=args.batch_size, attempts=args.attempts
            )
    except (OSError, ValueError, RuntimeError, httpx.HTTPError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        print("NOTE: existing sent/ACK logs, if created, are preserved; never delete evidence.")
        return 1

    print(f"PASS: HTTP-ACKed vaccination records={accepted}; batches={batches}")
    print(f"Sent log: {args.out / 'sent.jsonl'}")
    print(f"ACK log:  {args.out / 'ack.jsonl'}")
    print("LIMIT: broker confirms are not proof of worker DB commit or D1 durability.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
