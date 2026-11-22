# Milestone 3 — read path schema and offline test checkpoint

**Student terminal date:** 2026-11-22 (EAT).  
**Branch:** `milestone-3`.  
**Status:** Initial schema and unit tests passed. **Live role/audit/cached queries and dashboard not yet verified**.

## Student-reported execution

Applied `prototype/read/schema.sql` using:

```sh
docker compose -f experiments/m2-cockroachdb/compose.yaml \
  exec -T roach1 ./cockroach sql --insecure --host=roach1:26257 \
  < prototype/read/schema.sql
```

The terminal showed `CREATE DATABASE`, `CREATE TABLE`, `CREATE INDEX`, and listed the new `read_audit` table alongside the vaccination, sensor, receipt, reject and mock-alert tables.

Executed:

```sh
PYTHONPATH=prototype python -m pytest -q \
  prototype/ingestion/tests prototype/worker/tests \
  prototype/sensors/tests prototype/read/tests
```

Reported: **29 passed, 1 third-party AnyIO deprecation warning, in 2.84 s**.

## Interpretation

The output establishes successful schema creation and offline validation of mocked read-access and caching behaviors on the student's Mac. No live FastAPI HTTP request with role tokens, persistent read-audit entry, or dashboard interaction was included in this checkpoint. The `estimated_row_count` values printed by CockroachDB's `SHOW TABLES` are estimates; they do not reliably establish exact counts of prior smoke-test records.

**Pending:** run a live authenticated read check (analyst global scope, district officer scope, 403 on cross-district access, cached repeat reads, and durable `read_audit` rows); inspect browser dashboard; measure latency and visibility under M4.

**Source provenance:** Derived from student-shared terminal output, not independently executed by ChatGPT on the student's Mac. No real health data, credentials or SMS contacts should be committed. Significant AI assistance requires declaration in each examination submission.
