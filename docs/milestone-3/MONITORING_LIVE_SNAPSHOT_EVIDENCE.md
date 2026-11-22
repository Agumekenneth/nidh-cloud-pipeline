# Milestone 3 — live monitoring snapshot after RabbitMQ recovery

**Student-provided UTC capture time:** `2026-11-22T15:13:08.070609+00:00` (18:13:08 EAT)  
**Branch:** `milestone-3`  
**Status:** **PASS** — all three monitoring sources reachable; four M3 queues empty at the capture instant.

## Command

```bash
PYTHONPATH=prototype python -m monitoring.snapshot
```

The student's command wrote `evidence/raw/m3-monitor-94370a6a0fc0.json` (local, Git-ignored). Final stdout:

```text
Saved read-only monitoring snapshot to: evidence/raw/m3-monitor-94370a6a0fc0.json
PASS: captured API, all four M3 RabbitMQ queues, and CockroachDB totals
```

## Observations

| Area | Observed |
|---|---|
| Errors | `{}` |
| FastAPI uptime | `1286.971` seconds |
| API vaccination requests, records, failures | 0, 0, 0 (since restart) |
| API sensor requests, records, failures | 0, 0, 0 (since restart) |
| API ACK latency p50/p95/p99 | `null`; sample count 0 for each type |
| `nidh.m3.vaccination.p0` | quorum, running; ready=0, unacknowledged=0, total=0 |
| `nidh.m3.vaccination.p1` | quorum, running; ready=0, unacknowledged=0, total=0 |
| `nidh.m3.vaccination.p2` | quorum, running; ready=0, unacknowledged=0, total=0 |
| `nidh.m3.sensor.readings` | quorum, running; ready=0, unacknowledged=0, total=0 |
| CockroachDB vaccinations | 11 |
| CockroachDB submission receipts | 12 |
| CockroachDB sensor readings | 2 |
| CockroachDB mock SMS alerts | 1 |
| CockroachDB read audit records | 8 |
| CockroachDB record-ID conflicts | 0 |
| CockroachDB rejected messages | 0 |

## Interpretation and limitations

- This confirms **live reachability** and point-in-time read-only monitoring for the FastAPI, RabbitMQ Management API, and CockroachDB components; no source errors were returned.
- In-process API metrics reset on restart, so 0 confirmed requests since the restart is expected. No new traffic was generated during this snapshot. `null` latency percentiles **do not** indicate zero latency or achievement of a target; no samples were available.
- The M3 quorum queues were empty at this point; the older M2 queues were intentionally excluded from M3 monitoring.
- DB totals include older synthetic smoke-test data. This snapshot does not itself establish run-scoped sent/ACK/DB reconciliation or durability under an acknowledged hard-kill trial.
- Previous failed snapshot `evidence/raw/m3-monitor-f0ed9fa293b1.json` remains part of the local audit trail and must not be deleted.
- The OOM incident and subsequent quorum recovery are documented in `RABBITMQ_OOM_RECOVERY_EVIDENCE.md`.

Recorded solely from the student's shared terminal output, not a model-executed remote check. The examination requires acknowledgement of significant AI assistance in the relevant milestone.
