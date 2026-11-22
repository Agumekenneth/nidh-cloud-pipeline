"""Thread-safe in-process ingestion metrics; no external metrics service.

Counters reset when the FastAPI process restarts. Success latencies represent
HTTP request's internal synchronous RabbitMQ publication time, not DB commit
latency. Rolling 60-second rates are descriptive, not E1/E2 results.
"""
from __future__ import annotations

from collections import deque
from math import ceil
from threading import Lock
import time
from typing import Callable

KINDS = ("vaccination", "sensor")
WINDOW_SECONDS = 60.0
MAX_EVENTS = 20_000


def nearest_rank(values: list[float], percentile: float) -> float | None:
    """Exact nearest-rank percentile for a nonempty small sample."""
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, ceil(percentile * len(ordered)) - 1)
    return round(ordered[index], 3)


class MetricsRecorder:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._started = clock()
        self._lock = Lock()
        self._counters = {
            kind: {"requests": 0, "confirmed_records": 0,
                   "failed_requests": 0, "validation_errors": 0}
            for kind in KINDS
        }
        self._events: dict[str, deque[tuple[float, int, float]]] = {
            kind: deque(maxlen=MAX_EVENTS) for kind in KINDS
        }

    def request(self, kind: str) -> None:
        with self._lock:
            self._counters[kind]["requests"] += 1

    def success(self, kind: str, records: int, latency_ms: float) -> None:
        with self._lock:
            self._counters[kind]["confirmed_records"] += records
            self._events[kind].append((self._clock(), records, float(latency_ms)))

    def failure(self, kind: str) -> None:
        with self._lock:
            self._counters[kind]["failed_requests"] += 1

    def validation_error(self, kind: str) -> None:
        with self._lock:
            self._counters[kind]["validation_errors"] += 1

    def snapshot(self) -> dict:
        with self._lock:
            current = self._clock()
            elapsed = max(0.001, current - self._started)
            window_duration = min(WINDOW_SECONDS, elapsed)
            result = {
                "uptime_seconds": round(elapsed, 3),
                "window_seconds": WINDOW_SECONDS,
                "observed_window_seconds": round(window_duration, 3),
                "warning": "Process-local counters reset on restart; 422 validation errors excluded from requests",
            }
            for kind in KINDS:
                history = [
                    (count, latency)
                    for ts, count, latency in self._events[kind]
                    if ts >= current - WINDOW_SECONDS
                ]
                total_records = sum(n for n, _ in history)
                durations = [latency for _, latency in history]
                result[kind] = {
                    **self._counters[kind],
                    "confirmed_requests_in_window": len(history),
                    "confirmed_records_in_window": total_records,
                    "confirmed_records_per_second": round(total_records / window_duration, 3),
                    "ack_latency_ms": {
                        "sample_count": len(durations),
                        "p50": nearest_rank(durations, 0.50),
                        "p95": nearest_rank(durations, 0.95),
                        "p99": nearest_rank(durations, 0.99),
                    },
                }
            return result


RECORDER = MetricsRecorder()
