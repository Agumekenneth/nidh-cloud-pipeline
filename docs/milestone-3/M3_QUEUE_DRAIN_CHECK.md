# Milestone 3 — RabbitMQ queue-drain inspection

**Observed in student-provided Mac terminal:** 2026-11-22 (EAT; exact command time not separately recorded).  
**Branch:** `milestone-3`.  
**Result:** PASS — all four dedicated M3 RabbitMQ queues reported zero ready, unacknowledged and total messages at the inspection point.

## Command

```bash
docker compose -f experiments/m2-rabbitmq/compose.yaml \
  exec -T rmq1 rabbitmqctl list_queues \
  -p / name messages_ready messages_unacknowledged messages
```

## Observed queue counts

| Queue | Ready | Unacknowledged | Total | Scope |
|---|---:|---:|---:|---|
| `nidh.m3.vaccination.p0` | 0 | 0 | 0 | M3 |
| `nidh.m3.vaccination.p1` | 0 | 0 | 0 | M3 |
| `nidh.m3.vaccination.p2` | 0 | 0 | 0 | M3 |
| `nidh.m3.sensor.readings` | 0 | 0 | 0 | M3 |
| `nidh.vaccination.p0` | 23 | 0 | 23 | Earlier M2 experiment |
| `nidh.vaccination.p1` | 20 | 0 | 20 | Earlier M2 experiment |
| `nidh.vaccination.p2` | 18 | 0 | 18 | Earlier M2 experiment |

**Earlier M2 queues retain 61 ready messages. Do not delete, purge or misreport them as M3 lag.** The terminal's `Timeout: 60.0 seconds ...` line is a CLI timeout setting/message and was followed by the completed queue listing; no command timeout failure is shown.

## Reconciliation context and limitations

The student's prior controlled run `m3-submission-82ade31303ca` reported 10 sent and acknowledged UUIDs, 10 durable `submission_receipts` with `accepted` outcome, zero missing receipt IDs, zero unlinked canonical vaccinations, and zero logical dose keys associated with multiple canonical dose IDs. This RabbitMQ inspection independently establishes that the dedicated M3 queues were empty **at the check time**, after that run.

This is useful **initial functional reconciliation evidence**, but does not cover global phantom checks, uncertain ACK windows, all historical runs, worker/database/broker failure injection, sustained throughput, 20 D1 trials, or full E1–E6. These are logical container replicas on one Mac, not independently resilient availability zones. **Do not claim Annex C's full zero-loss property has been proved.**

Values transcribed from the student's terminal. Assistant has not executed RabbitMQ commands on the student's Mac. No credentials included. Significant AI assistance must be declared in milestone submissions.
