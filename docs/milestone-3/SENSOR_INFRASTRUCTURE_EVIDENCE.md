# Milestone 3 — sensor pipeline infrastructure verification

**Date reported by student:** 2026-11-22 (EAT)  
**Branch:** `milestone-3`  
**Evidence status:** Passed initial schema, topology, and offline-unit checks. End-to-end sensor ingestion and mock-alert processing **not yet run**.

## Commands and student-reported results

1. Applied `prototype/sensors/schema.sql` to the existing three-node local CockroachDB cluster:

```sh
docker compose -f experiments/m2-cockroachdb/compose.yaml \
  exec -T roach1 ./cockroach sql --insecure --host=roach1:26257 \
  < prototype/sensors/schema.sql
```

Result: `CREATE DATABASE`, `CREATE TABLE`, `CREATE INDEX`, `CREATE TABLE`, and `SHOW TABLES` showing the new `sensor_readings` and `mock_sms_alerts` tables among existing NIDH M3 tables. Reported estimated row counts for these new tables: 0.

2. Ran `python prototype/sensors/setup_topology.py`. Result:

```text
PASS: separate sensor queue nidh.m3.sensor.readings declared durable quorum
No M2 or vaccination exchange/queue changed.
```

3. Checked effective sensor queue Raft voter membership:

```sh
docker compose -f experiments/m2-rabbitmq/compose.yaml \
  exec -T rmq1 rabbitmq-queues quorum_status --vhost / nidh.m3.sensor.readings
```

Reported: `rabbit@rmq1` = leader/voter; `rabbit@rmq2`, `rabbit@rmq3` = followers/voters; each reported Last Log Index = Last Written = Last Applied = Commit Index = 2, Term = 1.

4. Ran:

```sh
PYTHONPATH=prototype python -m pytest -q \
  prototype/ingestion/tests prototype/worker/tests prototype/sensors/tests
```

Result: **20 passed, 1 third-party AnyIO deprecation warning, 2.99 s**.

## Interpretation / limitations

This verifies schema creation, sensor queue voter membership and unit-test behavior in the student's local environment. It does **not** yet prove live sensor end-to-end processing, persistence, mock SMS alert creation, burst throughput, fault survival, 20-run Annex C durability, isolation under load, or a full reproducible M3 demonstration. The default 2–8°C alert threshold is an **assumption**, not a limit specified numerically by the examination paper. All data must remain wholly synthetic; the SMS gateway must write mock entries only.

**Provenance:** transcription of student-provided Mac terminal outputs; not independently re-executed on the student's Mac by ChatGPT. Significant AI contribution to scripts/docs must be declared in the milestone submission.
