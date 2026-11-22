# Milestone 3 — controlled 10-record vaccination reconciliation

**Student terminal date:** 2026-11-22 (EAT)  
**Branch:** `milestone-3`  
**Status:** **PASS** — run-scoped, controlled ACK-to-CockroachDB receipt reconciliation; full Annex C and queue-drain verification still pending.

## Input evidence

Existing student-local run:
- Sent: `evidence/raw/m3-submission-82ade31303ca/sent.jsonl`
- ACK: `evidence/raw/m3-submission-82ade31303ca/ack.jsonl`
- The source run sent 2 HTTP batches of 5 records each; both acknowledged on first attempt.

The student executed:

```bash
PYTHONPATH=prototype python -m integration.reconcile_submission \
  --run evidence/raw/m3-submission-82ade31303ca
```

Observed stdout:

```text
Sent attempt events: 10; unique UUIDs: 10
ACK events: 10; unique UUIDs: 10
Database receipts for ACK IDs: 10
Receipt outcomes: {'accepted': 10}
Missing ACK IDs in DB: 0
Missing canonical dose links: 0
Unexpected receipt outcomes: 0
Logical dose keys with >1 canonical dose: 0
PASS: every ACKed UUID has a durable accepted/duplicate receipt linked to a canonical dose
LIMIT: run-scoped receipt check only; full Annex C needs queue drain, global sent/ACK reconciliation and fault trials
```

## Interpretation and remaining acceptance gates

**Verified (this run):** Ten sent/ACK UUIDs match ten committed `submission_receipts` rows; all ten outcomes are `accepted`, all link to canonical vaccinations; no missing ACKed IDs, invalid outcomes or multiple canonical dose associations for the observed run.

**Not established:** RabbitMQ queue lag had reached zero at the inspection point; the global absence of phantom vaccinations outside the run; sustained loads or performance percentiles; failover; 20 ACK-then-kill repetitions; 500-row replay/100 concurrent edits; Annex C reconciliation over all messages and queues. Do not claim the complete zero-loss invariant from this one run.

**Evidence provenance:** Transcribed from student-provided Mac terminal stdout. Assistant did not independently execute on the student Mac. No real health data or credentials are included; user-local raw logs are Git-ignored and should be retained for examination.
