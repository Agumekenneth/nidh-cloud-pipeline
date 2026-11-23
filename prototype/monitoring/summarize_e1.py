"""Aggregate existing E1 monitoring JSONL without modifying raw evidence.

Usage:
  python -m monitoring.summarize_e1
Outputs one JSON object to stdout; skips missing metrics and states sample coverage.
"""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

FILES = {
    "R1": Path("evidence/raw/m4-monitor-5b78b4887f1f.jsonl"),
    "R2": Path("evidence/raw/m4-e1-r2-monitor.jsonl"),
    "R3": Path("evidence/raw/m4-e1-r3-monitor.jsonl"),
}
MEM_UNIT = {"b": 1, "kib": 1024, "mib": 1024**2, "gib": 1024**3,
            "kb": 1000, "mb": 1000**2, "gb": 1000**3}


def memory_mib(text: object) -> float | None:
    if not isinstance(text, str):
        return None
    # Docker MemUsage is usually "123.4MiB / 2GiB".
    first = text.split("/", 1)[0].strip()
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*([a-zA-Z]+)", first)
    if not match:
        return None
    mult = MEM_UNIT.get(match.group(2).lower())
    return round(float(match.group(1)) * mult / 1024**2, 3) if mult else None


def cpu_pct(text: object) -> float | None:
    if not isinstance(text, str):
        return None
    try:
        return float(text.strip().removesuffix("%"))
    except ValueError:
        return None


def summary(values: list[float]) -> dict:
    if not values:
        return {"samples": 0, "mean": None, "peak": None}
    return {"samples": len(values), "mean": round(statistics.mean(values), 3),
            "peak": round(max(values), 3)}


def analyze(path: Path) -> dict:
    if not path.is_file():
        return {"error": f"Monitoring source missing: {path}"}
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    queue_depths: dict[str, list[float]] = {}
    docker_cpu: dict[str, list[float]] = {}
    docker_memory: dict[str, list[float]] = {}
    db_counts: dict[str, list[int]] = {}
    errors: dict[str, int] = {}
    for row in rows:
        for key in row.get("errors", {}):
            errors[key] = errors.get(key, 0) + 1
        data = row.get("data", {})
        for name, state in data.get("rabbitmq_m3_queues", {}).items():
            if not isinstance(state, dict):
                continue
            if isinstance(state.get("total"), (float, int)):
                queue_depths.setdefault(name, []).append(float(state["total"]))
        for name, state in data.get("docker", {}).items():
            if not isinstance(state, dict):
                continue
            cpu = cpu_pct(state.get("cpu_percent"))
            mem = memory_mib(state.get("memory_usage"))
            if cpu is not None:
                docker_cpu.setdefault(name, []).append(cpu)
            if mem is not None:
                docker_memory.setdefault(name, []).append(mem)
        for name, value in data.get("cockroachdb", {}).items():
            if isinstance(value, int):
                db_counts.setdefault(name, []).append(value)
    return {
        "source": str(path),
        "samples": len(rows),
        "samples_with_errors": sum(bool(r.get("errors")) for r in rows),
        "error_source_occurrences": errors,
        "observed_duration_seconds": (
            round(float(rows[-1]["relative_seconds"]) -
                  float(rows[0]["relative_seconds"]), 3)
            if len(rows) > 1 else None
        ),
        "queue_total_depth": {key: summary(v) for key, v in sorted(queue_depths.items())},
        "docker_cpu_percent": {key: summary(v) for key, v in sorted(docker_cpu.items())},
        "docker_memory_mib": {key: summary(v) for key, v in sorted(docker_memory.items())},
        "database_counters_global": {
            key: {"observations": len(v), "first": v[0], "last": v[-1],
                  "observed_delta": v[-1] - v[0]}
            for key, v in sorted(db_counts.items()) if v
        },
        "caveats": [
            "Docker CPU percent can exceed 100% on multicore hosts.",
            "Memory numbers reflect Docker container usage, not total host memory.",
            "Queue peaks are five-second sample peaks, not absolute peaks.",
            "DB counters include historical runs; observed deltas are not run-scoped reconciliation.",
            "Time-series sampling may not exactly align with workload start/end.",
        ],
    }


def main() -> None:
    print(json.dumps({key: analyze(path) for key, path in FILES.items()},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
