"""Annex A E1 synthetic load runner; no network writes without --execute.

Dry-run is the default. Real runs use a 600 s / k=20 plan or an explicitly
labelled short rehearsal. This is NOT a full Annex C reconciliation tool.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import platform
import random
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

from generator.generate import vaccination, sensor
from generator.submit import append_events, confirmed_response, secure_local_endpoint

K = 20
VACCINE_RATE = 611 / K
SENSOR_RATE = 53 / K
FACILITIES = 3200 // K
SENSOR_PATH = "/v1/sensors/readings"
SENSOR_ACK = "rabbitmq_sensor_quorum_publisher_confirm"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    x = (len(ordered) - 1) * fraction
    lo, hi = math.floor(x), math.ceil(x)
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (x - lo), 3)


def planned_counts(duration: int) -> tuple[int, int]:
    return round(VACCINE_RATE * duration), round(SENSOR_RATE * duration)


def git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True,
            timeout=4, check=True
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


class Evidence:
    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=False)
        self._lock = asyncio.Lock()

    async def record(self, name: str, items: list[dict]) -> None:
        if not items:
            return
        async with self._lock:
            await asyncio.to_thread(append_events, self.directory / name, items)


async def run(args: argparse.Namespace) -> int:
    count_v, count_s = planned_counts(args.duration)
    # Separate synthetic child pools prevent routine cross-run logical-dose collisions.
    # A repeated scored run requires a fresh --child-offset to avoid reusing IDs.
    fixed_offsets = {"R1": 100000, "R2": 200000, "R3": 300000}
    child_offset = (args.child_offset if args.child_offset is not None else
                    fixed_offsets.get(args.repetition, 500000 + uuid.uuid4().int % 300000))
    if child_offset < 0 or child_offset + count_v > 1_000_000:
        raise ValueError("Synthetic child-offset range exceeds the Annex B million-child pool")
    out = args.out or Path("evidence/raw") / f"m4-e1-{args.repetition.lower()}-{uuid.uuid4().hex[:12]}"
    allowed = Path("evidence/raw").resolve()
    if not out.resolve().is_relative_to(allowed):
        raise ValueError("Evidence directory must be inside evidence/raw")
    if out.exists():
        raise ValueError("Refusing to overwrite an existing evidence directory")

    if not args.execute:
        print("DRY RUN — no HTTP requests, no data or evidence files written")
        print(json.dumps({
            "experiment": "E1", "k": K, "duration_seconds": args.duration,
            "vaccination_target_rate": VACCINE_RATE,
            "sensor_target_rate": SENSOR_RATE,
            "planned_vaccinations": count_v, "planned_sensors": count_s,
            "vaccination_batch_size": args.batch_size,
            "max_in_flight": args.concurrency, "child_offset": child_offset,
            "output_if_executed": str(out),
        }, indent=2))
        return 0

    evidence = Evidence(out)
    started_utc = utc_now()
    started = time.monotonic()
    base_url = args.api.rstrip("/")
    endpoint_v = secure_local_endpoint(base_url)
    endpoint_s = base_url + SENSOR_PATH
    config = {
        "experiment": "E1" if args.duration == 600 else "E1-rehearsal-not-scored",
        "run_label": args.repetition,
        "k": K, "duration_seconds": args.duration,
        "planned_vaccinations": count_v, "planned_sensors": count_s,
        "target_vaccination_rate": VACCINE_RATE, "target_sensor_rate": SENSOR_RATE,
        "batch_size": args.batch_size, "concurrency": args.concurrency,
        "child_offset": child_offset,
        "started_utc": started_utc, "git_commit": git_sha(),
        "python": platform.python_version(), "platform": platform.platform(),
        "api": base_url,
        "ack_boundary": "broker publisher confirm, not SQL commit",
        "limitations": [
            "Append-only log fsync may affect achieved throughput.",
            "Client-local ACK log can miss an acknowledged response after process crash.",
            "Reconciliation, queue lag, database persistence and resource profiling are separate.",
            "Cluster has no configured CockroachDB Enterprise key (prior observation)."
        ],
    }
    await evidence.record("manifest.jsonl", [config])
    gate = asyncio.Semaphore(args.concurrency)
    results: dict[str, int] = {
        "vaccination_acked": 0, "vaccination_unconfirmed": 0,
        "sensor_acked": 0, "sensor_unconfirmed": 0,
        "vaccination_batches_confirmed": 0, "requests_issued": 0,
        "http_4xx": 0, "http_5xx": 0, "transport_errors": 0,
    }
    vaccine_latencies: list[float] = []
    sensor_latencies: list[float] = []
    rng_v = random.Random(args.seed)
    rng_s = random.Random(args.seed + 1)
    source_start = datetime.now(timezone.utc)
    attempts = [0, 0]
    tasks: set[asyncio.Task] = set()

    async with httpx.AsyncClient(timeout=httpx.Timeout(25.0), trust_env=False,
                                 limits=httpx.Limits(max_connections=args.concurrency)) as client:
        async def submit_v(batch: list[dict], batch_id: str) -> None:
            ids = [x["record_id"] for x in batch]
            async with gate:
                await evidence.record("sent.jsonl", [
                    {"ts": utc_now(), "kind": "vaccination", "batch_id": batch_id,
                     "record_id": rid, "attempt": 1} for rid in ids
                ])
                results["requests_issued"] += 1
                start = time.monotonic()
                try:
                    response = await client.post(endpoint_v, json={"records": batch})
                    latency = (time.monotonic() - start) * 1000
                    if confirmed_response(response, batch):
                        await evidence.record("ack.jsonl", [
                            {"ts": utc_now(), "kind": "vaccination", "batch_id": batch_id,
                             "record_id": rid, "ack_stage": "rabbitmq_quorum_publisher_confirm"}
                            for rid in ids
                        ])
                        results["vaccination_acked"] += len(batch)
                        results["vaccination_batches_confirmed"] += 1
                        vaccine_latencies.append(latency)
                    else:
                        results["vaccination_unconfirmed"] += len(batch)
                        results["http_4xx"] += int(400 <= response.status_code < 500)
                        results["http_5xx"] += int(response.status_code >= 500)
                        await evidence.record("errors.jsonl", [{
                            "ts": utc_now(), "kind": "vaccination",
                            "batch_id": batch_id, "status": response.status_code,
                            "reason": "no exact positive broker confirmation"
                        }])
                except httpx.RequestError:
                    results["vaccination_unconfirmed"] += len(batch)
                    results["transport_errors"] += 1
                    await evidence.record("errors.jsonl", [{
                        "ts": utc_now(), "kind": "vaccination", "batch_id": batch_id,
                        "reason": "transport error; outcome uncertain"
                    }])

        async def submit_s(item: dict, index: int) -> None:
            async with gate:
                # Sensor schema has no UUID; index/reading timestamp are run-scoped evidence.
                await evidence.record("sensor_sent.jsonl", [{
                    "ts": utc_now(), "index": index, "reading": item
                }])
                results["requests_issued"] += 1
                start = time.monotonic()
                try:
                    response = await client.post(endpoint_s, json=item)
                    latency = (time.monotonic() - start) * 1000
                    payload = response.json() if response.status_code == 200 else {}
                    if (response.status_code == 200 and isinstance(payload, dict)
                        and payload.get("status") == "acknowledged"
                        and payload.get("ack_stage") == SENSOR_ACK
                        and payload.get("sensor_id") == item["sensor_id"]):
                        await evidence.record("sensor_ack.jsonl", [{
                            "ts": utc_now(), "index": index,
                            "sensor_id": item["sensor_id"], "reading_ts": item["ts"],
                            "ack_stage": SENSOR_ACK
                        }])
                        results["sensor_acked"] += 1
                        sensor_latencies.append(latency)
                    else:
                        results["sensor_unconfirmed"] += 1
                        results["http_4xx"] += int(400 <= response.status_code < 500)
                        results["http_5xx"] += int(response.status_code >= 500)
                        await evidence.record("errors.jsonl", [{
                            "ts": utc_now(), "kind": "sensor", "index": index,
                            "status": response.status_code, "reason": "no positive sensor confirm"
                        }])
                except (httpx.RequestError, ValueError):
                    results["sensor_unconfirmed"] += 1
                    results["transport_errors"] += 1
                    await evidence.record("errors.jsonl", [{
                        "ts": utc_now(), "kind": "sensor", "index": index,
                        "reason": "transport/response error; outcome uncertain"
                    }])

        # Generate and schedule at monotonic-clock deadlines. Bounded task backlog:
        # stop early rather than silently overload this shared-memory Mac.
        v_index, s_index = 0, 0
        next_v = started
        next_s = started
        while v_index < count_v or s_index < count_s:
            if len(tasks) >= args.concurrency * 4:
                raise RuntimeError("Overload guard: task backlog exceeded bound; evidence preserved")
            now = time.monotonic()
            if v_index < count_v and next_v <= next_s:
                n = min(args.batch_size, count_v - v_index)
                batch = [vaccination(child_offset + v_index + j, rng_v, source_start, FACILITIES)
                         for j in range(n)]
                v_index += n
                deadline = started + v_index / VACCINE_RATE
                task = asyncio.create_task(submit_v(batch, uuid.uuid4().hex))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
                next_v = deadline
            elif s_index < count_s:
                item = sensor(s_index, rng_s, source_start, FACILITIES)
                task = asyncio.create_task(submit_s(item, s_index))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
                s_index += 1
                next_s = started + s_index / SENSOR_RATE
            if v_index >= count_v:
                next_v = float("inf")
            if s_index >= count_s:
                next_s = float("inf")
            delay = min(next_v, next_s) - time.monotonic()
            if math.isfinite(delay) and delay > 0:
                await asyncio.sleep(delay)
        if tasks:
            await asyncio.gather(*tasks)
    elapsed = time.monotonic() - started
    summary = {
        **config, "finished_utc": utc_now(),
        "elapsed_seconds": round(elapsed, 3), **results,
        "vaccination_acked_per_second": round(results["vaccination_acked"] / elapsed, 3),
        "sensor_acked_per_second": round(results["sensor_acked"] / elapsed, 3),
        "vaccination_http_ack_latency_ms": {
            "samples": len(vaccine_latencies), "p50": percentile(vaccine_latencies, .50),
            "p95": percentile(vaccine_latencies, .95),
            "p99": percentile(vaccine_latencies, .99)
        },
        "sensor_http_ack_latency_ms": {
            "samples": len(sensor_latencies), "p50": percentile(sensor_latencies, .50),
            "p95": percentile(sensor_latencies, .95),
            "p99": percentile(sensor_latencies, .99)
        },
        "reconciled": False,
    }
    await evidence.record("summary.jsonl", [summary])
    print(json.dumps(summary, indent=2))
    print(f"Evidence directory: {out}")
    print("NOT RECONCILED: do not claim zero loss, phantom records or duplicates.")
    return 0 if not (results["vaccination_unconfirmed"] or results["sensor_unconfirmed"]) else 2


def main() -> int:
    parser = argparse.ArgumentParser(description="NIDH E1 rate-controlled local synthetic workload")
    parser.add_argument("--execute", action="store_true", help="Actually transmit synthetic records")
    parser.add_argument("--duration", type=int, default=600)
    parser.add_argument("--repetition", choices=["R1", "R2", "R3", "DRY"], default="DRY")
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--child-offset", type=int, default=None,
                        help="New, unused child-index range for this run; defaults to separated ranges")
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.duration < 1 or args.duration > 600:
        parser.error("--duration must be 1..600 seconds")
    if args.execute and args.duration != 600 and args.duration > 30:
        parser.error("Rehearsals must be at most 30 s; E1 scored run must use 600 s")
    if args.execute and args.duration == 600 and args.repetition == "DRY":
        parser.error("600 s runs require --repetition R1, R2 or R3")
    if not 1 <= args.batch_size <= 100 or not 1 <= args.concurrency <= 16:
        parser.error("--batch-size must be 1..100 and --concurrency 1..16")
    if args.api != "http://127.0.0.1:8000":
        parser.error("Only the NIDH local API at http://127.0.0.1:8000 is allowed")
    try:
        return asyncio.run(run(args))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("Any existing evidence directory was preserved.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
