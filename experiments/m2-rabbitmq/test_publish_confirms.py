#!/usr/bin/env python3
"""Non-destructive RabbitMQ quorum-queue publisher-confirm pilot.

Publish a small batch of wholly synthetic events via x-modulus-hash and verify
all three partition queue-depth counters grow. No consumption, node kills, or
global Docker operations are performed. NOT the Annex C 20-run durability test.

Dependency: pika (install in this experiment's own .venv).
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import pika

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
EXCHANGE = "nidh.vaccination.partitions"
QUEUES = tuple(f"nidh.vaccination.p{i}" for i in range(3))
API = "http://127.0.0.1:15682/api"
VHOST = quote("/", safe="")


def read_credentials():
    path = HERE / ".env"
    if not path.exists():
        raise RuntimeError("Missing experiment .env; follow README and keep it untracked.")
    data = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            data[key] = value.strip()
    user, password = data.get("NIDH_RMQ_USER"), data.get("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("Missing RabbitMQ user/password in .env")
    return user, password


def queue_counts(user: str, password: str) -> dict[str, int]:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    counts = {}
    for name in QUEUES:
        url = f"{API}/queues/{VHOST}/{quote(name, safe='')}"
        req = Request(url, headers={"Authorization": f"Basic {token}"})
        with urlopen(req, timeout=15) as response:
            payload = json.loads(response.read().decode())
        if payload.get("type") != "quorum":
            raise RuntimeError(f"{name} is not a quorum queue")
        counts[name] = int(payload.get("messages", 0))
    return counts


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--count", type=int, default=60)
    args = p.parse_args()
    if not 3 <= args.count <= 500:
        p.error("--count must be between 3 and 500")
    user, password = read_credentials()
    before = queue_counts(user, password)

    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host="127.0.0.1",
            port=5673,
            credentials=pika.PlainCredentials(user, password),
            heartbeat=60,
            blocked_connection_timeout=30,
            connection_attempts=3,
            retry_delay=2,
            socket_timeout=15,
        )
    )
    ids = []
    try:
        channel = connection.channel()
        info = channel.exchange_declare(exchange=EXCHANGE, passive=True)
        if info is None:
            raise RuntimeError("Exchange not found")
        channel.confirm_delivery()
        for i in range(args.count):
            record_id = str(uuid.uuid4())
            child = f"SYN-{i + 1:010d}"  # synthetic only; routing key stays stable for a child
            body = json.dumps({
                "record_id": record_id,
                "child_id": child,
                "facility_id": f"F{(i % 3200) + 1:04d}",
                "district_id": f"D{(i % 150) + 1:03d}",
                "vaccine_code": "BCG",
                "dose_no": 1,
                "synthetic": True,
            }, separators=(",", ":")).encode()
            # Pika BlockingChannel's confirm mode waits synchronously for Basic.Ack.
            # Successful publishes return None in Pika 1.5.0; Nack/Return
            # produce NackError/UnroutableError rather than returning False.
            # Never interpret a bare None as confirmation without confirm_delivery().
            result = channel.basic_publish(
                exchange=EXCHANGE,
                routing_key=child,
                body=body,
                mandatory=True,
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=2,
                    message_id=record_id,
                    timestamp=int(time.time()),
                ),
            )
            # The blocking publisher-confirm API does NOT return True to signal
            # broker acceptance. Catch explicit negative returns defensively
            # for other supported Pika versions; successful 1.5.0 calls return None.
            if result is False:
                raise RuntimeError(f"Broker returned a negative publish result for {record_id}")
            ids.append(record_id)
    finally:
        if connection.is_open:
            connection.close()

    after = {}
    for attempt in range(10):
        after = queue_counts(user, password)
        if sum(after.values()) - sum(before.values()) >= len(ids):
            break
        time.sleep(1)

    delta = {name: after[name] - before[name] for name in QUEUES}
    result = {
        "test": "rabbitmq_quorum_partition_publisher_confirm_smoke",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "broker_version": "4.3.8 (from pilot compose; verify with cluster_status)",
        "sent_count": args.count,
        "positive_publish_confirms": len(ids),
        "before_depth": before,
        "after_depth": after,
        "depth_increase": delta,
        "record_ids": ids,
        "notes": "Pika blocking publisher-confirm calls completed without NackError/UnroutableError; no consumer, crash or durable-recovery test performed. Counts are API snapshots.",
    }
    dest = ROOT / "evidence" / "raw" / "m2-rabbitmq"
    dest.mkdir(parents=True, exist_ok=True)
    evidence_file = dest / f"publisher_confirm_{int(time.time())}.json"
    evidence_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Publisher confirmations: {len(ids)} / {args.count}")
    for name, change in delta.items():
        print(f"{name}: +{change} messages (current depth {after[name]})")
    print(f"Evidence: {evidence_file.relative_to(ROOT)} (excluded from Git)")
    if sum(delta.values()) != len(ids):
        print("CHECK FAILED: total queue-depth increase does not equal confirmed publishes.", file=sys.stderr)
        return 2
    if not all(value > 0 for value in delta.values()):
        print("CHECK FAILED: one or more logical partitions received zero events.", file=sys.stderr)
        return 3
    print("PASS: all published messages confirmed, and depth increase accounts for all IDs across three partitions.")
    print("NOT YET PROVEN: confirmed-message survival after crash, or M4 latency/throughput objectives.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, pika.exceptions.AMQPError, HTTPError, URLError, ValueError) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
