"""E6: synthetic duplicate, replay and concurrent-conflict experiment."""

import argparse
import asyncio
import json
import os
import random
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx
import psycopg

from generator.generate import vaccination
from generator.submit import confirmed_response
from monitoring.snapshot import queue_snapshot

ROOT = Path("evidence/raw/m4-e6")
API = "http://127.0.0.1:8000/v1/vaccinations/batch"
DB = os.getenv(
    "NIDH_DB_URL",
    "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable",
)


def utc():
    return datetime.now(timezone.utc).isoformat()


def write(name, data):
    with (ROOT / name).open("a", encoding="utf-8") as file:
        file.write(json.dumps(data, default=str) + "\n")
        file.flush()
        os.fsync(file.fileno())


def make_records(offset, count):
    rng = random.Random(20261123 + offset)
    start = datetime.now(timezone.utc)
    return [
        vaccination(offset + i, rng, start, 160)
        for i in range(count)
    ]


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()

    print("=== E6 DUPLICATES AND CONFLICTS ===")
    print("100 batches x 10 records")
    print("3% of batches resent once")
    print("One 500-record batch replayed three times")
    print("100 concurrent conflicting-submission pairs")
    print("One additional UUID-payload misuse test")

    if not args.execute:
        print("DRY RUN: No data submitted.")
        return

    if ROOT.exists():
        raise RuntimeError("E6 evidence already exists; refusing overwrite")

    queues = queue_snapshot()
    if any(q["total"] for q in queues.values()):
        raise RuntimeError("Queues must be empty before E6")

    ROOT.mkdir(parents=True)
    write("manifest.jsonl", {
        "experiment": "E6",
        "started_utc": utc(),
        "k": 20,
        "child_offset": 750000,
        "synthetic_only": True,
        "concurrent_edit_limitation":
            "Tests conflicting submissions; no dedicated edit endpoint",
    })

    semaphore = asyncio.Semaphore(8)
    stats = Counter()

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(120),
        trust_env=False,
        limits=httpx.Limits(max_connections=8),
    ) as client:

        async def submit(records, stage):
            async with semaphore:
                ids = [r["record_id"] for r in records]

                write("sent.jsonl", {
                    "ts": utc(),
                    "stage": stage,
                    "record_ids": ids,
                    "count": len(records),
                })

                try:
                    response = await client.post(
                        API, json={"records": records}
                    )

                    ok = confirmed_response(response, records)

                    write("responses.jsonl", {
                        "ts": utc(),
                        "stage": stage,
                        "status": response.status_code,
                        "confirmed": ok,
                        "count": len(records),
                    })

                    if ok:
                        write("ack.jsonl", {
                            "ts": utc(),
                            "stage": stage,
                            "record_ids": ids,
                            "ack_stage":
                                "rabbitmq_quorum_publisher_confirm",
                        })
                        stats["confirmed_requests"] += 1
                        stats["confirmed_events"] += len(records)
                    else:
                        stats["unconfirmed_requests"] += 1

                    return ok

                except (httpx.RequestError, ValueError) as exc:
                    stats["transport_errors"] += 1
                    write("errors.jsonl", {
                        "ts": utc(),
                        "stage": stage,
                        "error_type": type(exc).__name__,
                        "count": len(records),
                    })
                    return False

        # Test A: 100 original batches, exactly 3 resubmitted.
        print("\n=== A: 3% BATCH RESUBMISSION ===", flush=True)

        originals = make_records(750000, 1000)
        batches = [
            originals[i:i + 10]
            for i in range(0, 1000, 10)
        ]

        for i, batch in enumerate(batches):
            await submit(batch, f"original_batch_{i:03d}")

        for i in (10, 40, 70):
            await submit(batches[i], f"replay_batch_{i:03d}")

        # Test B: original 500-record batch + three replays.
        print("\n=== B: 500-RECORD TRIPLE REPLAY ===", flush=True)

        large_batch = make_records(760000, 500)

        await submit(large_batch, "large_original")

        for attempt in range(1, 4):
            await submit(large_batch, f"large_replay_{attempt}")

        # Test C: 100 pairs with identical logical dose keys.
        # The second record differs in device_id and UUID.
        print("\n=== C: 100 CONCURRENT CONFLICT PAIRS ===", flush=True)

        base = make_records(765000, 100)

        pairs = []
        for record in base:
            alternate = dict(record)
            alternate["record_id"] = str(uuid.uuid4())
            alternate["device_id"] = "SYN-TABLET-9999"
            pairs.append((record, alternate))

        # Limit concurrency while preserving overlap within each pair.
        for i in range(0, len(pairs), 8):
            tasks = []
            for j, (original, alternate) in enumerate(pairs[i:i + 8]):
                n = i + j
                tasks.append(submit([original], f"conflict_a_{n}"))
                tasks.append(submit([alternate], f"conflict_b_{n}"))
            await asyncio.gather(*tasks)

        # Test D: same UUID, different immutable payload.
        print("\n=== D: UUID-PAYLOAD CONFLICT ===", flush=True)

        special = make_records(766000, 1)[0]
        await submit([special], "uuid_original")

        altered = dict(special)
        altered["device_id"] = "SYN-TABLET-9999"
        await submit([altered], "uuid_payload_conflict")

    write("summary.jsonl", {
        "finished_utc": utc(),
        "stats": dict(stats),
        "reconciliation": "pending",
    })

    print("\n=== E6 SUBMISSION SUMMARY ===")
    print(json.dumps(dict(stats), indent=2))
    print("Evidence:", ROOT)
    print("Database reconciliation: PENDING")


if __name__ == "__main__":
    asyncio.run(main())
