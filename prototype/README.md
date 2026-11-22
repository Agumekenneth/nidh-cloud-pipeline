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

## First full pipeline smoke test (after schema and offline unit tests pass)

This test uses only new M3 queues and the `nidh_m3` database. Do not recreate the M2 dataset and do not delete Docker volumes.

From **repository root**, with `prototype/.venv` activated, pull latest changes and ensure all six containers are running. Update the M3 SQL schema once more if necessary:

```bash
git pull --ff-only origin milestone-3
python -m pip install -r prototype/requirements.txt
docker compose -f experiments/m2-cockroachdb/compose.yaml exec -T roach1 \
  ./cockroach sql --insecure --host=roach1:26257 < prototype/db/schema.sql
```

Use **three separate terminals**, each in the repository root. Activate the same environment and load the trusted local RabbitMQ `.env` credentials into each relevant terminal:

**Terminal 1 — Worker**

```bash
source prototype/.venv/bin/activate
set -a
source experiments/m2-rabbitmq/.env
set +a
PYTHONPATH=prototype python -m worker.processor
```

**Terminal 2 — FastAPI**

```bash
source prototype/.venv/bin/activate
set -a
source experiments/m2-rabbitmq/.env
set +a
PYTHONPATH=prototype python -m uvicorn ingestion.app:app --host 127.0.0.1 --port 8000
```

**Terminal 3 — Integration smoke**

```bash
source prototype/.venv/bin/activate
PYTHONPATH=prototype python prototype/integration/smoke_test.py
```

The smoke script submits a newly generated synthetic vaccination, retransmits the **same UUID and payload**, then sends a different UUID for the same logical dose. Expect one canonical dose, two receipts (`accepted` and `duplicate`) and no reused-UUID conflict, once the worker processes all three broker deliveries. Raw test data remains in local Docker volumes for later reconciliation.

**Safety and exam boundaries:** The localhost API and DB are **not TLS-protected**, and are only approved for Annex B synthetic data. This is a sequential smoke test and does not prove sustained load, 100 simultaneous conflicts, full-system crash recovery or the Annex C 20 hard-kill repetitions. Stop the worker and API with Ctrl+C, not by deleting queues or volumes.
