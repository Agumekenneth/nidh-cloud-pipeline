# Milestone 3 — ingestion API, first implementation slice

**Not yet a complete Milestone 3 submission.** This initial slice implements only the synthetic vaccination batch API and RabbitMQ quorum publisher-ACK boundary, with offline input validation tests. The consumer, operational database, sensor path, read/dashboard, generator, one-command Compose startup and full Annex C reconciliation are still pending.

## Setup (host-based FastAPI, isolated Python venv)

From the repository root, first start the *existing*, state-preserving broker cluster and distributed database:

```bash
cd experiments/m2-rabbitmq && docker compose up -d && cd ../..
cd experiments/m2-cockroachdb && docker compose up -d && cd ../..
```

**Do not rerun `cockroach init`** on the existing persistent cluster. If the three quorum queues already exist, `setup_partitions.py` need not be rerun. Verify cluster status before tests. RabbitMQ credential values remain only in `experiments/m2-rabbitmq/.env` (Git-ignored).

Create Python environment and install pinned requirements:

```bash
python3 -m venv prototype/.venv
source prototype/.venv/bin/activate
python -m pip install -r prototype/requirements.txt
PYTHONPATH=prototype python -m pytest -q prototype/ingestion/tests
```

The test suite does **not** publish messages.

### Run the API using local RabbitMQ credentials without printing them

From repo root with the `prototype/.venv` activated:

```bash
set -a
source experiments/m2-rabbitmq/.env
set +a
PYTHONPATH=prototype python -m uvicorn ingestion.app:app --host 127.0.0.1 --port 8000
```

**Warning:** shell-sourcing a local `.env` file assumes it is trusted and contains valid shell assignments; do not source unknown files or print credentials. This experiment remains synthetic-only, without TLS or RBAC, localhost-bound.

API paths:
- `GET /health` is **liveness only**, not broker quorum health.
- `GET /metrics` exposes coarse in-process counter data.
- `POST /v1/vaccinations/batch` accepts 1–500 validated synthetic records with per-record UUIDv4 and timezone-aware timestamps.
- HTTP 200 only after each message has received a synchronous RabbitMQ publisher confirmation. A 503 is an **uncertain** outcome; retry the **same UUIDs**. The API neither stores a durable receipt nor commits to CockroachDB yet.

The ingestion service is a **development component**, and must not be represented as complete M3 until it is connected to a durable/idempotent consumer and reconciliation.

See `/docs` for the OpenAPI schema.

## Immediate next step

Run the offline validation tests and share the output. After they pass, add the consumer and CockroachDB receipt schema, and then a reproducible integration smoke test. Do not create the Day-7 `m3-prototype` tag yet.
