"""Read-only extensions for the local synthetic NIDH practical dashboard.

Do not expose this dashboard beyond loopback; raw evidence can contain synthetic IDs.
Never runs fault injection, touches RabbitMQ data, alters tables, or reads env secrets.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence" / "raw"
PATTERNS = {
    "E1": "m4-e1-*", "E2": "m4-e2-*", "E3": "m4-e3-*",
    "E4": "m4-e4-*", "E5": "m4-e5-*", "E6": "m4-e6*",
    "D1": "m4-annex-c-d1*", "SQL": "m4-optimisation-verification*",
}
# Read a small, fixed allowlist: no event-by-event IDs, credentials or request payloads.
FILES = ("summary.json", "summary.jsonl", "reconciliation.json", "benchmark.json", "trial_results.jsonl")
SAFE_FIELDS = {
    "experiment", "run_label", "elapsed_seconds", "duration_seconds", "planned_vaccinations",
    "planned_sensors", "vaccination_acked", "sensor_acked", "vaccination_unconfirmed",
    "sensor_unconfirmed", "vaccination_acked_per_second", "sensor_acked_per_second",
    "vaccination_http_ack_latency_ms", "sensor_http_ack_latency_ms", "http_4xx",
    "http_5xx", "transport_errors", "requests", "successes", "failures", "virtual_users",
    "passed_run_scoped", "queue_drained", "counts", "issues", "global_annex_c_proven",
    "checks", "checks_passed", "reconciled", "stop_reason", "termination_reason",
    "duration", "latency", "p95", "p50", "p99", "samples", "median_ms",
    "indexed", "primary_scan", "indexed_ms", "primary_scan_ms",
    "indexed_median_ms", "primary_scan_median_ms", "summary", "comparison",
    "acknowledged_loss_zero", "logical_duplicates_zero", "canonical_doses_unique",
    "twenty_receipts", "queue_totals", "status", "result", "pass", "passed",
    "vaccination_ack_unique", "vaccination_db_receipts_for_ack", "sensor_ack_unique",
    "sensor_db_records_for_ack", "vaccination_lost_acked_uuids", "sensor_lost_acked_keys",
}


def sanitize(obj: Any, depth: int = 0) -> Any:
    if depth > 7:
        return "…"
    if isinstance(obj, dict):
        return {k: sanitize(v, depth+1) for k, v in obj.items() if k in SAFE_FIELDS}
    if isinstance(obj, list):
        return [sanitize(x, depth+1) for x in obj[:12]]
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    return None


def read_summary(path: Path):
    if path.stat().st_size > 2_000_000:
        return {"note": "Large evidence file omitted"}
    try:
        if path.suffix == ".jsonl":
            lines = path.read_text(encoding="utf-8").splitlines()
            if path.name == "trial_results.jsonl":
                count = 0
                for line in lines:
                    if line.strip():
                        json.loads(line)
                        count += 1
                return {"trial_entries": count, "note": "Count of trial entries, not proof they all passed"}
            parsed = json.loads(next(x for x in reversed(lines) if x.strip()))
        else:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        return sanitize(parsed)
    except (OSError, ValueError, StopIteration):
        return {"note": "Unreadable evidence file"}


def saved_evidence():
    results = {}
    for kind, pattern in PATTERNS.items():
        folders = sorted((p for p in EVIDENCE.glob(pattern) if p.is_dir()),
                         key=lambda p: p.name) if EVIDENCE.exists() else []
        entries = []
        for folder in folders[-15:]:
            summaries = {}
            for name in FILES:
                file = folder / name
                if file.is_file():
                    summaries[name] = read_summary(file)
            entries.append({"folder": folder.name, "files": summaries,
                            "available": sorted(p.name for p in folder.iterdir() if p.is_file() and p.name in FILES)})
        results[kind] = {"folder_count": len(folders), "entries": entries}
    return {"groups": results, "notice": (
        "Read-only summaries from local files. Missing results remain unavailable; "
        "archived evidence is NOT a live re-run. File summaries show only selected fields."
    )}


def docker_resources():
    names = [f"nidh-m2-{kind}-{node}-1" for kind, node in
             (("rabbitmq", f"rmq{i}") for i in range(1,4))]
    names += [f"nidh-m2-cockroachdb-roach{i}-1" for i in range(1,4)]
    try:
        result = subprocess.run(
            ["docker", "stats", "--no-stream", "--format",
             "{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}", *names],
            cwd=ROOT, capture_output=True, text=True, timeout=15, check=False,
        )
        if result.returncode:
            return {"available": False, "message": "Docker stats unavailable"}
        rows = []
        for line in result.stdout.splitlines():
            fields = line.split("|", 3)
            if len(fields) == 4:
                rows.append(dict(zip(("container", "cpu", "memory", "memory_percent"), fields)))
        return {"available": True, "containers": rows, "note": "One instantaneous sample, not a CPU/RAM history"}
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "message": "Docker resource snapshot timed out"}
