#!/usr/bin/env python3
"""Compare confirmed synthetic UUIDs with RabbitMQ queue contents after failover.

Uses RabbitMQ's diagnostic management API 'get' with ack_requeue_true.
Messages are fetched and REQUEUED, never acknowledged for deletion.
This temporarily changes delivery state/order; run only with NO consumers.
Not a production API and not proof of full pipeline RPO.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
EXPERIMENT_EVIDENCE = ROOT / "evidence" / "raw" / "m2-rabbitmq"
BASE = "http://127.0.0.1:15682/api"
VHOST = quote("/", safe="")
QUEUES = [f"nidh.vaccination.p{i}" for i in range(3)]


def load_credentials() -> tuple[str, str]:
    path = HERE / ".env"
    if not path.exists():
        raise RuntimeError("Local .env file is missing")
    variables = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            variables[key] = value.strip()
    user = variables.get("NIDH_RMQ_USER")
    password = variables.get("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("Missing NIDH_RMQ_USER or NIDH_RMQ_PASSWORD")
    return user, password


def request(auth: str, method: str, route: str, payload: dict | None = None):
    req = Request(
        BASE + route,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        method=method,
        headers={
            "Authorization": f"Basic {auth}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"RabbitMQ API {method} {route}: HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"RabbitMQ API connection failed: {exc}") from exc


def queue_detail(auth: str, name: str) -> dict:
    return request(auth, "GET", f"/queues/{VHOST}/{quote(name, safe='')}")


def evidence_source(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    candidates = sorted(EXPERIMENT_EVIDENCE.glob("publisher_confirm_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for candidate in candidates:
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
            if data.get("sent_count") == 60 and data.get("positive_publish_confirms") == 60:
                return candidate
        except (ValueError, OSError):
            continue
    raise RuntimeError(f"No completed 60/60 publisher-confirm evidence found in {EXPERIMENT_EVIDENCE}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", help="Optional path to the 60/60 publisher confirmation JSON")
    args = parser.parse_args()

    source = evidence_source(args.evidence)
    report = json.loads(source.read_text(encoding="utf-8"))
    confirmed_ids = report.get("record_ids")
    if not isinstance(confirmed_ids, list) or len(confirmed_ids) != 60:
        raise RuntimeError(f"Publisher evidence at {source} does not contain exactly 60 record_ids")
    if len(set(confirmed_ids)) != 60:
        raise RuntimeError("Publisher evidence contains duplicate UUIDs")
    if report.get("positive_publish_confirms") != 60:
        raise RuntimeError("Evidence does not report 60 positive publisher confirmations")

    username, password = load_credentials()
    auth = base64.b64encode(f"{username}:{password}".encode()).decode()
    before = {name: queue_detail(auth, name) for name in QUEUES}

    for name, state in before.items():
        if state.get("type") != "quorum" or state.get("state") != "running":
            raise RuntimeError(f"{name}: queue is not a running quorum queue")
        if int(state.get("messages_unacknowledged", -1)) != 0:
            raise RuntimeError(f"{name}: outstanding unacknowledged messages; no diagnostic fetch performed")
    ready_counts = {name: int(state.get("messages_ready", 0)) for name, state in before.items()}
    if sum(ready_counts.values()) != 61:
        raise RuntimeError(f"Expected 61 ready messages from the observed snapshot; got {ready_counts}. No fetch performed.")

    print(f"Evidence file: {source}")
    print(f"Verified expected 60 unique UUIDs from the successful publisher test.")
    print("This diagnostic will temporarily FETCH AND REQUEUE 61 synthetic messages.")
    print("Run only with no active RabbitMQ consumers/publishers.")

    inspected: list[dict] = []
    for name, ready_count in ready_counts.items():
        route = f"/queues/{VHOST}/{quote(name, safe='')}/get"
        messages = request(auth, "POST", route, {
            "count": ready_count,
            "ackmode": "ack_requeue_true",
            "encoding": "auto",
            "truncate": 50000,
        })
        if not isinstance(messages, list):
            raise RuntimeError(f"{name}: management API returned a non-list response")
        if len(messages) != ready_count:
            raise RuntimeError(f"{name}: expected {ready_count} fetched/requeued messages; got {len(messages)}")
        for msg in messages:
            raw = msg.get("payload")
            if msg.get("payload_encoding") == "base64":
                raw = base64.b64decode(raw).decode("utf-8")
            if not isinstance(raw, str):
                raise RuntimeError(f"{name}: invalid message payload encoding")
            obj = json.loads(raw)
            if obj.get("synthetic") is not True:
                raise RuntimeError(f"{name}: unexpected non-synthetic payload; stop and investigate")
            uid = obj.get("record_id")
            prop_id = msg.get("properties", {}).get("message_id")
            if uid != prop_id:
                raise RuntimeError(f"{name}: payload and AMQP message IDs differ for {uid}")
            inspected.append({"partition": name, "record_id": uid})
        print(f"{name}: inspected {len(messages)} synthetic records and requeued them")

    # Stats are asynchronously updated, so GET depth may lag briefly; the more
    # definitive correctness check is the 61 unique UUIDs returned and requeued.
    after = {name: queue_detail(auth, name) for name in QUEUES}
    after_ready = {name: int(state.get("messages_ready", 0)) for name, state in after.items()}
    observed = [m["record_id"] for m in inspected]
    counts = Counter(observed)
    observed_set = set(counts)
    expected = set(confirmed_ids)
    missing = sorted(expected - observed_set)
    extra = sorted(observed_set - expected)
    duplicates = sorted(uid for uid, count in counts.items() if count != 1)
    totals_restored = after_ready == ready_counts and all(
        int(state.get("messages_unacknowledged", -1)) == 0 for state in after.values()
    )

    outcome = {
        "test": "m2_quorum_uuid_identity_after_graceful_failover",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "expected_confirmed_count": len(expected),
        "observed_messages": len(observed),
        "unique_observed_count": len(observed_set),
        "pre_ready": ready_counts,
        "post_ready": after_ready,
        "missing_confirmed_ids": missing,
        "unexpected_extra_ids": extra,
        "duplicates": duplicates,
        "queue_depth_restored": totals_restored,
        "pass": not missing and not duplicates and len(extra) == 1 and totals_restored,
        "note": "Diagnostic API fetched/requeued messages; delivery order may change. No consumer ACK for deletion.",
    }
    out = EXPERIMENT_EVIDENCE / "post_failover_uuid_verification.json"
    out.write_text(json.dumps(outcome, indent=2), encoding="utf-8")
    print(f"Confirmed UUIDs missing: {len(missing)}")
    print(f"Extra UUIDs beyond the confirmed batch: {len(extra)} (expected earlier single message)")
    print(f"Duplicate UUIDs in queue snapshot: {len(duplicates)}")
    print(f"Queue depths restored: {totals_restored}; post-depth: {after_ready}")
    print(f"Evidence: {out.relative_to(ROOT)} (Git-ignored)")
    if not outcome["pass"]:
        print("FAIL: UUID reconciliation did not meet the controlled test criteria.", file=sys.stderr)
        return 2
    print("PASS: all 60 confirmed UUIDs are present exactly once after graceful failover.")
    print("NOT YET PROVEN: abrupt broker kill or end-to-end DB durability.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
