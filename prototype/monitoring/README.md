# M3 local monitoring — initial implementation

**Not an M4 benchmark.** Designed for localhost with synthetic data only.
The API records successful synchronous RabbitMQ publisher-confirm duration
and per-process counts for vaccination and sensor requests.

## Data sources

- `GET /metrics`: original counters, preserved for compatibility.
- `GET /metrics/detailed`: in-memory counts and 60-second rolling confirmed
  record rates, plus observed nearest-rank p50/p95/p99 of producer ACK
  durations. Resets when API process restarts. An empty sample returns null.
- RabbitMQ management API: M3-only queue counts, ready, unacknowledged and
  total, with state and queue type. The older M2 queues are **not** included.
- CockroachDB: point-in-time totals for vaccinations, receipts, rejects,
  sensors, mock SMS, UUID conflicts and read audit. Counts include previous
  synthetic experiments and are **not** per-run reconciliation.

The instrumentation records 2xx published requests and broker-confirmation
failures. Malformed HTTP 422 requests are handled by FastAPI before route
handlers and **are not counted** in these request metrics yet. This limitation
must be disclosed in any error-rate calculation. Producer ACK latency
is not request round-trip time nor worker commit latency.

## Run tests without infrastructure access

```bash
source prototype/.venv/bin/activate
PYTHONPATH=prototype python -m pytest -q \
  prototype/ingestion/tests prototype/worker/tests \
  prototype/sensors/tests prototype/read/tests \
  prototype/generator/tests prototype/monitoring/tests
```

Expected suite size: 57 tests (previously 50, seven new).

## Live snapshot (after tests)

FastAPI must be **restarted** so the new detailed-metrics route is loaded.
Keep existing worker processes running; do not restart Docker or reset data.

From the repository root in a separate shell with virtual environment
activated, source the trusted local RabbitMQ `.env` (do not print secrets):

```bash
set -a
source experiments/m2-rabbitmq/.env
set +a
PYTHONPATH=prototype python -m monitoring.snapshot
```

The script reads `http://127.0.0.1:8000/metrics/detailed`, RabbitMQ
management on `127.0.0.1:15682` and CockroachDB on `127.0.0.1:26259`.
It writes a new, non-overwriting JSON file under `evidence/raw/`,
already ignored by Git. It does **not** consume, purge, publish, modify DB
rows or stop any containers. Failure of any source is reported with a short
exception type and nonzero exit status; API secrets are never included.

Interpretation: a **single point-in-time snapshot** does not demonstrate
sustained E1/E2 throughput, E3 concurrent latency, D1 durability, RPO=0
or reliability percentiles. The 500 ms ACK target is a *measured
workload percentile* requiring sufficient sample size and repeated
runs; do not claim it from one synthetic sample.

Keep raw evidence locally until examiner review. Disclose significant
AI assistance in the milestone submission.
