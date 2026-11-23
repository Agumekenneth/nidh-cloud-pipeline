"""Read-only M4 E1/E2 time-series sampler for the local NIDH stack.

Capture once every N seconds for a specified duration. Separate process from
the workload runner so it also records failed / interrupted experiments.
Never stops/restarts containers or purges queues. Docker stats are scoped only
to the six NIDH containers; sensitive environment values are never printed.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from monitoring.snapshot import collect

NODES = tuple(
    f"nidh-m2-{project}-{kind}{n}-1"
    for project, kind in (("rabbitmq", "rmq"), ("cockroachdb", "roach"))
    for n in (1, 2, 3)
)


def docker_stats() -> dict:
    """One bounded Docker stats sample; no other projects are queried."""
    cmd = [
        "docker", "stats", "--no-stream", "--format",
        "{{json .}}", *NODES,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    if result.returncode:
        raise RuntimeError("Docker stats unavailable")
    output = {}
    for line in result.stdout.splitlines():
        data = json.loads(line)
        name = data.get("Name") or data.get("Container")
        if name not in NODES:
            raise ValueError("Unexpected container in Docker output")
        output[name] = {
            "cpu_percent": data.get("CPUPerc"),
            "memory_usage": data.get("MemUsage"),
            "memory_percent": data.get("MemPerc"),
            "network_io": data.get("NetIO"),
            "block_io": data.get("BlockIO"),
        }
    if set(output) != set(NODES):
        raise ValueError("Some NIDH container stats are missing")
    return output


def capture() -> dict:
    sample = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "monotonic_seconds": time.monotonic(),
        "data": {},
        "errors": {},
    }
    try:
        sample["data"]["docker"] = docker_stats()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        sample["errors"]["docker"] = type(exc).__name__
    # Existing M3 snapshot captures API, four queue depths and CockroachDB
    # totals. Its error strings are sanitized and contain no credentials.
    snapshot = collect()
    sample["data"].update(snapshot["components"])
    sample["errors"].update(snapshot["errors"])
    return sample


def sample_loop(duration: int, interval: int, output: Path) -> dict:
    """Write timestamped append-only JSONL; report failure without falsifying data."""
    base = Path("evidence/raw").resolve()
    if not output.resolve().is_relative_to(base):
        raise ValueError("Output must be within evidence/raw")
    output.parent.mkdir(parents=True, exist_ok=True)
    count, failures = 0, 0
    started = time.monotonic()
    deadline = started + duration
    with output.open("x", encoding="utf-8") as handle:
        n = 0
        while True:
            scheduled = started + n * interval
            if scheduled > deadline:
                break
            delay = scheduled - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            record = capture()
            record["sample"] = n
            record["relative_seconds"] = round(time.monotonic() - started, 3)
            handle.write(json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
            count += 1
            failures += bool(record["errors"])
            n += 1
            if time.monotonic() > deadline:
                break
    return {"samples": count, "samples_with_errors": failures, "output": str(output)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Sample NIDH E1/E2 resources and queue depths")
    parser.add_argument("--duration", type=int, default=30)
    parser.add_argument("--interval", type=int, default=5)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    if not (5 <= args.duration <= 2100):
        parser.error("--duration must be 5..2100 seconds")
    if not (5 <= args.interval <= 60):
        parser.error("--interval must be 5..60 seconds")
    out = args.out or Path("evidence/raw") / f"m4-monitor-{uuid.uuid4().hex[:12]}.jsonl"
    try:
        summary = sample_loop(args.duration, args.interval, out)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}; partial evidence is retained", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2))
    if summary["samples_with_errors"]:
        print("WARNING: some snapshots have missing sources; inspect per-sample errors.")
        return 2
    print("PASS: read-only monitoring time series saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
