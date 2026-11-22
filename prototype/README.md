# NIDH — Milestone 3 synthetic cloud-data-pipeline prototype

**DSC3219 individual examination | Branch: `milestone-3` | Status: functional prototype verified, final packaging pending.**

This is a **local, synthetic-only distributed data pipeline** for vaccination events and cold-chain sensor readings, built on one MacBook. RabbitMQ and CockroachDB each use **three independently stoppable logical container nodes**, but **all containers share the same physical host**; this cannot demonstrate independent-host, availability-zone, or country-wide resilience.

## Implemented components

| Component | Implementation | Verified evidence |
|---|---|---|
| Vaccination ingestion | FastAPI `POST /v1/vaccinations/batch` (1–500 Annex B synthetic records), synchronous RabbitMQ quorum publisher confirmations; `503` on uncertain outcomes | Unit tests, controlled submission, post-recovery smoke |
| Broker | RabbitMQ 4.3.8, 3-node cluster, durable modulus-hash exchange `nidh.m3.vaccination.partitions`, three dedicated quorum partition queues | 3/3 voters and leader on each queue |
| Vaccine worker | `worker.processor`; SQL commit before broker ACK; UUID replay idempotency; one canonical dose per child/vaccine/dose; rejected payload store | One original, one replay, one distinct UUID duplicate; controlled 10 UUID receipts |
| Database | CockroachDB v26.2.12, three logical containers, `nidh_m3` SQL schema | DB receipt links and aggregate totals |
| Sensor path | `sensors.api` plus `sensors.worker`; separate quorum queue; assumed safe temperature range **2–8 °C**; durable **mock-only** SMS alerts | Earlier sensor end-to-end smoke and post-startup queue subscriptions |
| Reads/dashboard | Audited national analyst and district officer mock-token roles; 403 on unauthorized district; five-second aggregate cache; `/dashboard` | Browser, live smoke and access-control evidence |
| Generator and sender | Offline Annex B synthetic JSONL, controlled HTTP submissions, append-only sent and ACK event logs | 50 prior offline tests, 10-row batch, run-scoped reconciliation |
| Monitoring | `/metrics/detailed` counts, 60-second rates and observed ACK p50/p95/p99; read-only queue/db snapshot | 57/57 tests; successful three-source snapshot |
| Startup | `bash prototype/start_m3.sh` for **already provisioned** infrastructure; verifies cluster/quorum/DB, reuses API and launches missing workers | Live warm start, worker logs, post-recovery vaccine smoke |

**Prototype limitations:** no real patient data or SMS; no TLS for the local insecure SQL interface; mock read tokens rather than production identity federation; no independent physical failure domains; worker supervision/reconnection after repeated node failures not demonstrated; local-process monitoring resets on restart. Publisher-confirm ACK is **not** a statement that the worker has already committed to SQL.

## Requirements

- macOS or another local host supporting Bash, Docker Desktop / Compose, `curl`, `lsof`, `pgrep`, Python 3.12 and a Python venv.
- Docker containers and volumes for the **existing** `experiments/m2-rabbitmq/compose.yaml` and `experiments/m2-cockroachdb/compose.yaml` projects.
- Trusted local, Git-ignored `experiments/m2-rabbitmq/.env` containing `NIDH_RMQ_COOKIE`, `NIDH_RMQ_USER`, `NIDH_RMQ_PASSWORD`.
- Previously initialized `nidh_m3` schema from `prototype/db/schema.sql`; the M3 quorum queues previously declared by `prototype/messaging/setup_m3_topology.py`.
- Python dependencies pinned in `prototype/requirements.txt`:

```bash
python3 -m venv prototype/.venv
source prototype/.venv/bin/activate
python -m pip install -r prototype/requirements.txt
```

**Do not rerun `cockroach init` on an existing database, reset volumes, purge queues, or execute `docker compose down -v`.** The experimental `m2-couchdb` Compose file is **not** part of M3 runtime.

## One-command warm startup

From repository root after initial infrastructure/database/broker setup:

```bash
bash -n prototype/start_m3.sh
bash prototype/start_m3.sh status
bash prototype/start_m3.sh
```

The `status` mode is read-only and the default mode runs `docker compose start` for existing NIDH containers, verifies three live voting replicas for **each** M3 queue and existing SQL tables, reuses an existing FastAPI listener, and launches missing host workers. Logs/PID files of background-managed processes are saved under ignored `evidence/raw/m3-runtime/`. It does not bootstrap an empty clone. Read `docs/milestone-3/REPRODUCIBLE_WARM_START.md` for prerequisites and operational caveats.

The service endpoints include:

| Endpoint | Purpose |
|---|---|
| `http://127.0.0.1:8000/health` | API liveness only |
| `http://127.0.0.1:8000/docs` | Local OpenAPI documentation |
| `http://127.0.0.1:8000/metrics` | Legacy vaccination counts |
| `http://127.0.0.1:8000/metrics/detailed` | Process-local vaccination/sensor counters and observed ACK latencies |
| `http://127.0.0.1:8000/dashboard` | Synthetic coverage dashboard |
| `/v1/reads/summary`, `/v1/reads/districts/{district}` | Mock-token, audited aggregate reads |

**Mock RBAC note:** `NIDH_ANALYST_TOKEN`, `NIDH_OFFICER_TOKEN` and `NIDH_OFFICER_DISTRICT` must be configured **in the API process environment before starting the API** for read authorization. The warm-start script will *not* replace an existing API process; an API launched without these values will serve ingestion but protected reads will return 503. Keep token values out of Git, logs and screenshots.

## Offline tests

```bash
source prototype/.venv/bin/activate
PYTHONPATH=prototype python -m pytest -q \
  prototype/ingestion/tests prototype/worker/tests \
  prototype/sensors/tests prototype/read/tests \
  prototype/generator/tests prototype/monitoring/tests
```

**Student-observed on 2026-11-22:** 57 passed, one non-blocking AnyIO deprecation warning. The `pika.BlockingConnection` API also emits a future Pika 2.0 deprecation warning.

## Controlled synthetic validation

Keep the API and workers running. To run the small end-to-end vaccination smoke:

```bash
PYTHONPATH=prototype python prototype/integration/smoke_test.py
```

The script creates a **new synthetic child ID** and tests an accepted vaccination, same-UUID replay, and a different-UUID submission for the same logical dose. It expects exactly one canonical dose and two distinct receipts. The student verified this after recovering from a RabbitMQ OOM incident, with producer-confirm durations 391.938 ms, 146.504 ms and 78.862 ms. **These three observations are not a meaningful E1/E2 performance percentile.**

For a **controlled batch** from an already-generated, immutable JSONL source:

```bash
PYTHONPATH=prototype python -m generator.submit \
  --input data/generated/vaccinations.jsonl --batch-size 5 --attempts 3
```

The submitted UUIDs are logged before attempting HTTP, and a positive matching publisher-confirm response is required to append to the ACK log. A subsequent DB receipt reconciliation is needed. **Do not regenerate the source and call it a retry**: that would generate new UUIDs.

To reconcile an **existing actual run ID**, use the directory printed by the sender:

```bash
PYTHONPATH=prototype python -m integration.reconcile_submission \
  --run evidence/raw/m3-submission-82ade31303ca
```

**Student-observed:** 10/10 ACKed UUIDs matched committed `accepted` database receipts, no missing dose links, with the four M3 queues observed empty afterward. The earlier M2 experimental queues held 61 messages; they are separate and are not purged or counted as M3 lag.

To capture a read-only M3 monitoring snapshot, with trusted RabbitMQ credentials exported into your terminal:

```bash
set -a
source experiments/m2-rabbitmq/.env
set +a
PYTHONPATH=prototype python -m monitoring.snapshot
```

**Student-observed:** 2026-11-22 15:13:08 UTC — all three sources reachable, no collection errors, four empty M3 queues; database contained 11 vaccinations, 12 submission receipts, two sensor readings, one mock alert and eight read-audit entries at the snapshot instant. The API had been restarted, so its request counters were zero and ACK percentiles were `null` (no samples).

All raw local records and logs are under Git-ignored `data/generated/` and `evidence/raw/`. Do not commit secrets, credentials, or user data.

## Recovery and resource limits

On 2026-11-22, RabbitMQ `rmq1` and `rmq3` exited with code 137 and Docker `OOMKilled=true`; `rmq2` remained healthy. Existing container volumes were retained, the two containers were individually restarted, and all four quorum queues again showed 3/3 synchronized voters and an elected leader. A later vaccine smoke passed. This was **an unplanned resource incident**, *not* an Annex C D1 or E4 controlled fault experiment. This Mac also runs unrelated Docker projects; do not modify those projects during NIDH tests.

## Evidence and submission status

See `docs/milestone-3/` for signed-off observations, assumptions and verification records, including:

- `WARM_START_LIVE_EVIDENCE.md` and `WARM_START_WORKER_VERIFICATION.md`
- `RABBITMQ_OOM_RECOVERY_EVIDENCE.md`
- `MONITORING_OFFLINE_TEST_EVIDENCE.md` and `MONITORING_LIVE_SNAPSHOT_EVIDENCE.md`
- `CONTROLLED_VACCINATION_SUBMISSION_EVIDENCE.md`, `CONTROLLED_VACCINATION_RECONCILIATION_EVIDENCE.md`, `M3_QUEUE_DRAIN_CHECK.md`
- `POST_RECOVERY_VACCINATION_SMOKE_EVIDENCE.md`
- Earlier sensor, read/dashboard and infrastructure smoke evidence

**M3 remaining:** complete real third-party dependency/licensing register (`THIRD_PARTY.md`), student-verified contributions/AI-use declaration for each affected milestone, rehearse and record the maximum-five-minute demonstration, and check final submission criteria before creating Git tag `m3-prototype`.

**M4 remains separate:** prescribed E1–E6 load/fault testing, 20 acknowledged-hard-kill D1 trials, and full Annex C Lost/Phantom/duplicate reconciliation. Do not claim M3's small functional tests prove those results.

**Academic integrity:** This is an individual examination. All significant AI assistance with code, diagrams, tests or documentation must be disclosed in the required milestone submission. The student must be able to explain and reproduce the work without AI tools during supervised assessment.
