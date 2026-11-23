"""E3: 200 virtual dashboard users, 70/30 read mix, 600 seconds.

Synthetic localhost load only. 200 concurrent *user sessions*, not a promise
of 200 requests simultaneously in flight. Each virtual user independently
requests a read then thinks for a bounded interval. Must overlap an E1-rate
vaccination+sensor workload run in a separate terminal.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import random
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

import httpx

from generator.e1_load import Evidence, git_sha, percentile, utc_now
from monitoring.snapshot import queue_snapshot

BASE_URL = "http://127.0.0.1:8000"
USERS = 200
SUMMARY_USERS = 140
DURATION = 600


def classify(code: int) -> str:
    if code == 200:
        return "ok"
    if code == 401 or code == 403:
        return "auth_error"
    if code == 429:
        return "rate_limited"
    if 500 <= code <= 599:
        return "server_error"
    return "other_http_error"


async def run(args: argparse.Namespace) -> int:
    out = args.out or Path("evidence/raw") / f"m4-e3-{uuid.uuid4().hex[:12]}"
    if not out.resolve().is_relative_to(Path("evidence/raw").resolve()):
        raise ValueError("Evidence directory must be within evidence/raw")
    if out.exists():
        raise ValueError("Refusing to overwrite evidence")
    manifest = {
        "experiment": "E3" if args.duration == DURATION else "E3-rehearsal-not-scored",
        "duration_seconds": args.duration,
        "virtual_users": USERS,
        "summary_users": SUMMARY_USERS,
        "facility_users": USERS - SUMMARY_USERS,
        "intended_mix": {"hot_summary": 0.7, "facility": 0.3},
        "think_seconds": args.think_seconds,
        "request_timeout_seconds": args.request_timeout,
        "max_queue": args.max_queue,
        "api": BASE_URL,
        "git_commit": git_sha(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "limitations": [
            "Virtual users are concurrent sessions, not 200 continuously in-flight requests.",
            "Each authorized read writes an audit record; read QPS is affected by think time.",
            "Concurrent E1-rate writes must be launched separately and independently reconciled.",
            "A safety stop makes a run partial; no score claim for full-duration completion.",
            "HTTP read success does not prove absence of delayed vaccination commits.",
        ],
    }
    if not args.execute:
        print("DRY RUN: no HTTP requests and no files written.")
        print(json.dumps({**manifest, "output_if_executed": str(out)}, indent=2))
        return 0

    token = os.getenv("NIDH_ANALYST_TOKEN", "")
    if len(token) < 16:
        raise ValueError("NIDH_ANALYST_TOKEN is missing or too short; do not log token")
    headers = {"X-NIDH-Token": token}
    # Preflight avoids a long run against a server that lacks the mock token.
    async with httpx.AsyncClient(base_url=BASE_URL, trust_env=False,
                                 timeout=httpx.Timeout(args.request_timeout)) as probe:
        try:
            response = await probe.get("/v1/reads/summary", headers=headers)
        except httpx.RequestError as exc:
            raise RuntimeError("Read API preflight unreachable") from exc
        if response.status_code != 200:
            raise RuntimeError(f"Read API preflight status {response.status_code}; check API mock role configuration")
        if response.json().get("role") != "national_analyst":
            raise RuntimeError("Read API preflight did not confirm analyst scope")
    queues = await asyncio.to_thread(queue_snapshot)
    if any(item["total"] for item in queues.values()):
        raise RuntimeError("M3 queues must be empty before E3 starts; concurrent writes start afterward")

    evidence = Evidence(out)
    manifest.update({"started_utc": utc_now(), "initial_queues": queues})
    await evidence.record("manifest.jsonl", [manifest])
    started = time.monotonic()
    deadline = started + args.duration
    stop = asyncio.Event()
    rng = random.Random(args.seed)
    # Stable assignment: 140 hot-summary users, 60 facility users.
    assignments = ["summary"] * SUMMARY_USERS + ["facility"] * (USERS - SUMMARY_USERS)
    rng.shuffle(assignments)
    latencies: dict[str, list[float]] = {"summary": [], "facility": []}
    counts: Counter = Counter()
    output_lock = asyncio.Lock()
    first_failure: str | None = None
    worst_queue = 0

    async with httpx.AsyncClient(
        base_url=BASE_URL,
        timeout=httpx.Timeout(args.request_timeout),
        trust_env=False,
        limits=httpx.Limits(max_connections=USERS, max_keepalive_connections=USERS),
    ) as client:
        async def virtual_user(index: int, kind: str):
            user_rng = random.Random(args.seed + 1000 + index)
            # stagger initial requests to avoid a one-instant artificial thundering herd
            await asyncio.sleep(user_rng.random() * args.think_seconds)
            while not stop.is_set() and time.monotonic() < deadline:
                if kind == "summary":
                    path = "/v1/reads/summary"
                else:
                    facility = user_rng.randint(1, 160)
                    path = f"/v1/reads/facilities/F{facility:04d}"
                start = time.monotonic()
                status = "transport_error"
                elapsed_ms = None
                try:
                    result = await client.get(path, headers=headers)
                    elapsed_ms = (time.monotonic() - start) * 1000
                    status = classify(result.status_code)
                    if status == "ok" and not isinstance(result.json(), dict):
                        status = "invalid_response"
                except (httpx.RequestError, ValueError):
                    elapsed_ms = (time.monotonic() - start) * 1000
                async with output_lock:
                    counts[(kind, status)] += 1
                    if status == "ok" and elapsed_ms is not None:
                        latencies[kind].append(elapsed_ms)
                # The user count remains 200 even when think time reduces request QPS.
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                await asyncio.sleep(min(remaining, args.think_seconds * (0.75 + user_rng.random() * 0.5)))

        async def guard():
            nonlocal first_failure, worst_queue
            while not stop.is_set() and time.monotonic() < deadline:
                try:
                    snapshot = await asyncio.to_thread(queue_snapshot)
                    depth = sum(item["total"] for item in snapshot.values())
                    worst_queue = max(worst_queue, depth)
                    await evidence.record("queue_guard.jsonl", [{
                        "ts": utc_now(), "total": depth, "queues": snapshot,
                    }])
                    if depth >= args.max_queue:
                        first_failure = "queue_depth_safety_guard"
                        stop.set()
                        break
                except (OSError, ValueError, RuntimeError, KeyError):
                    first_failure = "queue_monitor_unavailable"
                    stop.set()
                    break
                await asyncio.sleep(min(5.0, max(0.0, deadline - time.monotonic())))

        guard_task = asyncio.create_task(guard())
        user_tasks = [asyncio.create_task(virtual_user(i, kind))
                      for i, kind in enumerate(assignments)]
        try:
            await asyncio.gather(*user_tasks)
        finally:
            stop.set()
            await guard_task

    elapsed = time.monotonic() - started
    totals = {kind: sum(counts[(kind, status)] for status in
                       ("ok", "auth_error", "rate_limited", "server_error",
                        "other_http_error", "invalid_response", "transport_error"))
              for kind in ("summary", "facility")}
    total_requests = sum(totals.values())
    ok = sum(counts[(kind, "ok")] for kind in totals)
    summary = {
        **manifest,
        "finished_utc": utc_now(),
        "elapsed_seconds": round(elapsed, 3),
        "termination_reason": first_failure or "completed",
        "max_queue_observed": worst_queue,
        "requests": total_requests,
        "requests_by_kind": totals,
        "successful_requests": ok,
        "failed_requests": total_requests - ok,
        "success_percent": round(100 * ok / total_requests, 3) if total_requests else None,
        "actual_summary_percent": round(100 * totals["summary"] / total_requests, 3) if total_requests else None,
        "observed_read_rps": round(total_requests / elapsed, 3) if elapsed else None,
        "outcomes": {f"{kind}:{status}": n for (kind, status), n in sorted(counts.items())},
        "successful_latency_ms": {
            kind: {"samples": len(latencies[kind]),
                   "p50": percentile(latencies[kind], .50),
                   "p95": percentile(latencies[kind], .95),
                   "p99": percentile(latencies[kind], .99)}
            for kind in ("summary", "facility")
        },
        "phase_completed_as_planned": first_failure is None and elapsed >= args.duration,
        "write_reconciliation": "separate E1 simultaneous-run evidence required",
    }
    await evidence.record("summary.jsonl", [summary])
    print(json.dumps(summary, indent=2))
    print("Evidence directory:", out)
    return 0 if summary["phase_completed_as_planned"] and not summary["failed_requests"] else 2


def main() -> int:
    parser = argparse.ArgumentParser(description="E3 200 virtual concurrent dashboard users")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--duration", type=int, default=600)
    parser.add_argument("--think-seconds", type=float, default=10.0)
    parser.add_argument("--request-timeout", type=float, default=15.0)
    parser.add_argument("--max-queue", type=int, default=15000)
    parser.add_argument("--seed", type=int, default=43)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.duration != 600 and not (1 <= args.duration <= 30):
        parser.error("Scored E3 requires 600s; rehearsal must be 1..30s")
    if not 1 <= args.think_seconds <= 30 or not 1 <= args.request_timeout <= 30:
        parser.error("think-seconds and request-timeout must be 1..30")
    if not 100 <= args.max_queue <= 15000:
        parser.error("--max-queue must be 100..15000")
    try:
        return asyncio.run(run(args))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"FAIL: {type(exc).__name__}; source credentials never printed", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
