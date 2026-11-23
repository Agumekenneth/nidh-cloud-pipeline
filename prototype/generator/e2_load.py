"""E2 campaign/step-stress synthetic vaccination load driver.

Default DRY RUN. No network writes unless --execute. Preserves append-only
UUID-level sent and publisher-confirm ACK evidence in new run directories.
Requires empty M3 RabbitMQ queues at campaign entry; stress stages may inherit backlog.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import platform
import random
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

from generator.e1_load import Evidence, git_sha, percentile, utc_now
from generator.generate import vaccination
from generator.submit import confirmed_response, secure_local_endpoint
from monitoring.snapshot import queue_snapshot

K = 20
PLATEAU = 815 / K
CAMPAIGN_COUNT = 1_100_000 // K
# Exclusive, unique synthetic child windows on first execution only.
DEFAULT_OFFSETS = {"campaign": 400000, "stress2": 500000, "stress3": 600000}
DURATIONS = {"campaign": 1800, "stress2": 300, "stress3": 300}
COUNTS = {"campaign": CAMPAIGN_COUNT, "stress2": 24450, "stress3": 36675}
RATE = {"campaign": PLATEAU, "stress2": 2 * PLATEAU, "stress3": 3 * PLATEAU}


def campaign_fraction(t: float) -> float:
    """Integrated linear ramp(300), plateau(900), decay(600), fraction of unscaled volume."""
    t = max(0., min(1800., t))
    if t <= 300:
        area = t * t / 600.
    elif t <= 1200:
        area = 150. + (t - 300.)
    else:
        d = t - 1200.
        area = 1050. + d - d*d / 1200.
    return area / 1350.


def campaign_deadline(index: int, count: int = CAMPAIGN_COUNT) -> float:
    """Inverse normalized cumulative distribution; index is one-based."""
    if not 1 <= index <= count:
        raise ValueError("Campaign index must be within configured count")
    area = index / count * 1350.
    if area <= 150:
        return math.sqrt(600. * area)
    if area <= 1050:
        return area + 150.
    x = area - 1050.
    return 600. - math.sqrt(max(0., 360000. - 1200.*x)) + 1200.


async def run(args: argparse.Namespace) -> int:
    scored = not args.rehearsal
    phase = args.phase
    duration = 12 if args.rehearsal else DURATIONS[phase]
    count = (round(RATE[phase] * duration) if args.rehearsal else COUNTS[phase])
    offset = args.child_offset if args.child_offset is not None else (
        800000 + uuid.uuid4().int % 50000 if args.rehearsal else DEFAULT_OFFSETS[phase]
    )
    if offset < 0 or offset + count > 1_000_000:
        raise ValueError("Child index window exceeds million-child synthetic pool")
    out = args.out or Path("evidence/raw") / f"m4-e2-{phase}{'-rehearsal' if args.rehearsal else ''}-{uuid.uuid4().hex[:12]}"
    if not out.resolve().is_relative_to(Path("evidence/raw").resolve()):
        raise ValueError("Evidence directory must be inside evidence/raw")
    if out.exists():
        raise ValueError("Refusing to overwrite any evidence directory")
    config = {
        "experiment": "E2-rehearsal-not-scored" if args.rehearsal else "E2",
        "phase": phase, "k": K, "duration_seconds": duration,
        "planned_vaccinations": count, "nominal_plateau_rate": PLATEAU,
        "phase_rate": RATE[phase], "batch_size": args.batch_size,
        "concurrency": args.concurrency, "child_offset": offset,
        "rehearsal": args.rehearsal,
        "schedule": (
            "12-second fixed-rate rehearsal, NOT Annex A campaign shape" if args.rehearsal else
            "linear ramp 300s, flat 900s, linear decay 600s; normalize 55000 UUIDs"
            if phase == "campaign" else "constant step-stress rate"
        ),
        "campaign_normalized_peak_rate": (CAMPAIGN_COUNT / 1350. if phase == "campaign" and scored else None),
        "ack_boundary": "RabbitMQ publisher confirm; SQL commit checked separately",
        "git_commit": git_sha(), "python": platform.python_version(),
        "platform": platform.platform(), "api": args.api,
        "limitations": [
            "Worker/database commit performance is separate from publisher ACK throughput.",
            "Safety-triggered termination is not automatically proof of system saturation.",
            "Client-local ACK logs can miss a response after client crash.",
            "Reruns require unused child ranges; no replay is implied.",
            "Only vaccinations generated: Annex A E2 specifies no mandatory simultaneous sensor stream.",
        ],
    }
    if not args.execute:
        print("DRY RUN: No HTTP traffic, no evidence changes")
        print(json.dumps({**config, "output_if_executed": str(out)}, indent=2))
        return 0

    before = await asyncio.to_thread(queue_snapshot)
    if phase == "campaign" and any(q["total"] != 0 for q in before.values()):
        raise RuntimeError("All four M3 queues must be empty before campaign starts")
    if args.rehearsal and phase != "campaign":
        raise ValueError("Only the campaign supports rehearsals")
    config["started_utc"] = utc_now()
    config["queue_start"] = before
    evidence = Evidence(out)
    await evidence.record("manifest.jsonl", [config])
    started = time.monotonic()
    random_generator = random.Random(args.seed)
    source_start = datetime.now(timezone.utc)
    gate = asyncio.Semaphore(args.concurrency)
    tasks: set[asyncio.Task] = set()
    latencies: list[float] = []
    totals = {
        "vaccination_acked": 0, "vaccination_unconfirmed": 0,
        "vaccination_batches_confirmed": 0, "requests_issued": 0,
        "http_4xx": 0, "http_5xx": 0, "transport_errors": 0,
    }
    termination = "completed"
    max_queue_observed = 0
    max_queue_utc = None
    scheduled_records = 0

    async with httpx.AsyncClient(timeout=httpx.Timeout(25), trust_env=False,
                                 limits=httpx.Limits(max_connections=args.concurrency)) as client:
        async def submit(batch: list[dict], batch_id: str) -> None:
            async with gate:
                ids = [x["record_id"] for x in batch]
                await evidence.record("sent.jsonl", [
                    {"ts": utc_now(), "record_id": rid, "batch_id": batch_id, "attempt": 1}
                    for rid in ids
                ])
                totals["requests_issued"] += 1
                t0 = time.monotonic()
                try:
                    response = await client.post(secure_local_endpoint(args.api), json={"records": batch})
                    delay = (time.monotonic() - t0)*1000
                    if confirmed_response(response, batch):
                        await evidence.record("ack.jsonl", [
                            {"ts": utc_now(), "record_id": rid, "batch_id": batch_id,
                             "ack_stage": "rabbitmq_quorum_publisher_confirm"}
                            for rid in ids
                        ])
                        totals["vaccination_acked"] += len(batch)
                        totals["vaccination_batches_confirmed"] += 1
                        latencies.append(delay)
                    else:
                        totals["vaccination_unconfirmed"] += len(batch)
                        totals["http_4xx"] += int(400 <= response.status_code < 500)
                        totals["http_5xx"] += int(response.status_code >= 500)
                        await evidence.record("errors.jsonl", [
                            {"ts": utc_now(), "batch_id": batch_id,
                             "status": response.status_code, "reason": "no exact positive broker confirmation"}
                        ])
                except (httpx.RequestError, ValueError):
                    totals["vaccination_unconfirmed"] += len(batch)
                    totals["transport_errors"] += 1
                    await evidence.record("errors.jsonl", [
                        {"ts": utc_now(), "batch_id": batch_id,
                         "reason": "transport/response error; outcome uncertain"}
                    ])

        next_guard = started
        next_index = 0
        while next_index < count:
            if len(tasks) > args.concurrency * 4:
                termination = "client_task_backlog_guard"
                break
            now = time.monotonic()
            if now >= next_guard:
                try:
                    queues = await asyncio.to_thread(queue_snapshot)
                    outstanding = sum(q["total"] for q in queues.values())
                    max_queue_observed = max(max_queue_observed, outstanding)
                    max_queue_utc = utc_now()
                    await evidence.record("queue_guard.jsonl", [
                        {"ts": max_queue_utc, "total": outstanding, "queues": queues}
                    ])
                    if outstanding >= args.max_queue:
                        termination = "queue_depth_safety_guard"
                        break
                except (OSError, ValueError, RuntimeError, KeyError):
                    termination = "queue_monitor_unavailable"
                    break
                next_guard = time.monotonic() + args.guard_interval
            n = min(args.batch_size, count - next_index)
            idx_after = next_index + n
            deadline = (
                campaign_deadline(idx_after, count) if phase == "campaign" and scored
                else idx_after / RATE[phase]
            )
            # Schedule batch when its final record's target time is reached.
            delay = started + deadline - time.monotonic()
            if delay > 0:
                await asyncio.sleep(min(delay, max(0.01, next_guard - time.monotonic())))
                continue
            batch = [
                vaccination(offset + next_index + j, random_generator, source_start, 160)
                for j in range(n)
            ]
            next_index = idx_after
            scheduled_records += n
            task = asyncio.create_task(submit(batch, uuid.uuid4().hex))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=False)

    elapsed = time.monotonic() - started
    results = {
        **config, "finished_utc": utc_now(), "elapsed_seconds": round(elapsed, 3),
        "scheduled_vaccinations": scheduled_records,
        **totals, "termination_reason": termination,
        "max_queue_observed_by_guard": max_queue_observed,
        "queue_guard_last_sample_utc": max_queue_utc,
        "vaccination_acked_per_second": round(totals["vaccination_acked"] / elapsed, 3),
        "vaccination_http_batch_ack_latency_ms": {
            "samples": len(latencies), "p50": percentile(latencies, .5),
            "p95": percentile(latencies, .95), "p99": percentile(latencies, .99),
        },
        "reconciled": False,
    }
    await evidence.record("summary.jsonl", [results])
    print(json.dumps(results, indent=2))
    print(f"Evidence directory: {out}")
    print("NOT RECONCILED: wait for all M3 queues to drain; never purge or overwrite evidence.")
    return 0 if termination == "completed" and not totals["vaccination_unconfirmed"] else 2


def main() -> int:
    parser = argparse.ArgumentParser(description="E2 synthetic campaign/stress workload (dry-run by default)")
    parser.add_argument("--phase", choices=("campaign", "stress2", "stress3"), default="campaign")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--rehearsal", action="store_true", help="12-second fixed-rate non-scored rehearsal")
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--child-offset", type=int)
    parser.add_argument("--max-queue", type=int, default=15000,
                        help="Safety stop when observed M3 backlog reaches this value")
    parser.add_argument("--guard-interval", type=int, default=5)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.api != "http://127.0.0.1:8000":
        parser.error("Only local NIDH API is permitted")
    if not 1 <= args.batch_size <= 100 or not 1 <= args.concurrency <= 16:
        parser.error("Batch size 1..100, concurrency 1..16")
    if not 1000 <= args.max_queue <= 50000:
        parser.error("Safety backlog limit must be 1000..50000")
    if not 2 <= args.guard_interval <= 30:
        parser.error("Guard interval must be 2..30 seconds")
    if args.rehearsal and args.phase != "campaign":
        parser.error("Rehearsal supports campaign only")
    try:
        return asyncio.run(run(args))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("Existing evidence, if any, is preserved.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
