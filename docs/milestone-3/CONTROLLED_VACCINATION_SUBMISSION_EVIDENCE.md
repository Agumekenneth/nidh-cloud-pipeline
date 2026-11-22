# Milestone 3 — controlled vaccination submission and ACK log checkpoint

**Date (student's Mac):** 2026-11-22 (EAT).  
**Branch:** `milestone-3`.  
**Status:** PASS — two small HTTP vaccination batches each obtained an explicit
RabbitMQ quorum publisher-confirm response. **No DB reconciliation has yet
been performed for these ten UUIDs.**

## Student-run command

```bash
PYTHONPATH=prototype python -m generator.submit \
  --input data/generated/vaccinations.jsonl \
  --batch-size 5 \
  --attempts 3
```

Reported stdout:

```text
PASS: confirmed batch 1, records=5, attempt=1
PASS: confirmed batch 2, records=5, attempt=1
PASS: HTTP-ACKed vaccination records=10; batches=2
Sent log: evidence/raw/m3-submission-82ade31303ca/sent.jsonl
ACK log:  evidence/raw/m3-submission-82ade31303ca/ack.jsonl
LIMIT: broker confirms are not proof of worker DB commit or D1 durability.
```

The generator's earlier offline sample produced 10 synthetic vaccination
records averaging 1024 bytes each; the source file is stored locally and
Git-ignored.

## Interpretation and evidence limits

- **Confirmed:** ten distinct synthetic vaccination submissions were reported
  as HTTP-ACKed across two batches of five, each on attempt one (no retry).
- **Not verified yet:** source/ACK file contents, worker commits to CockroachDB
  for those exact UUIDs, database uniqueness/outcomes, queue drain, lost/phantom
  reconciliation, load p95, or any fault/durability trial. Do not infer worker
  persistence from a publisher confirmation.
- The append-only log files remain on the **student Mac**, under an ignored
  directory; do not commit raw evidence containing secrets or real data.
- These are **student-shared terminal observations**, not an independent
  execution by ChatGPT. Disclose significant AI assistance with scripts and
  documentation in the milestone submission.
