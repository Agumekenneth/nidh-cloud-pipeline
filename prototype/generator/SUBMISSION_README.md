# Controlled M3 synthetic submission and Annex C log preparation

The offline sample generator was verified by the student's Mac terminal with
**36 passed** unit tests, **10** vaccination records of **1,024 bytes each on
average**, and **10** sensor records of **100 bytes each on average**. The
generator itself did not submit traffic.

The new `prototype/generator/submit.py` implements a **small sequential
vaccination submission**, not an E1 or E2 rate-controlled load test. It reads
an existing JSONL file and requires a localhost FastAPI endpoint. Only
synthetic test records may be submitted.

## Before running

- Running 3-node RabbitMQ and 3-node CockroachDB clusters.
- Existing M3 vaccination worker listening on all three vaccination queues.
- FastAPI listening at `http://127.0.0.1:8000`.
- Virtual environment activated in a third terminal.
- A pre-generated JSONL file (default
  `data/generated/vaccinations.jsonl`).

**First verify offline tests.** From the repository root:

```bash
PYTHONPATH=prototype python -m pytest -q \
  prototype/ingestion/tests prototype/worker/tests \
  prototype/sensors/tests prototype/read/tests \
  prototype/generator/tests
```

## Send 10 generated records (small controlled test)

```bash
PYTHONPATH=prototype python -m generator.submit \
  --input data/generated/vaccinations.jsonl \
  --batch-size 5 \
  --attempts 3
```

The client creates a **new, non-overwriting** `evidence/raw/m3-submission-...`
directory (Git-ignored) containing:

- `sent.jsonl`: append-only per-attempt UUID, time, batch ID and batch hash,
  fsynced **before** each HTTP request.
- `ack.jsonl`: append-only per-UUID confirmed acknowledgements, fsynced
  **after** verifying HTTP 200 + exact IDs/count + RabbitMQ quorum ACK stage.

A 503, timeout or uncertain result is retried up to `--attempts`, always
with the **identical UUID and payload**. Inter-attempt delay is bounded
exponential backoff with jitter. A 4xx response or mismatched HTTP 200 stops
without logging an ACK.

**Important log safety:** abrupt client termination after receiving HTTP 200
but before fsyncing `ack.jsonl` can lead to an under-reported ACK. A
publisher confirmation also only establishes RabbitMQ delivery durability,
not a committed database receipt. For Annex C, wait for queue lag to
reach zero and reconcile both canonical IDs and durable UUID receipts; this
script alone does not prove no lost or phantom records. Never delete logs
during the examination.

The sender is deliberately restricted to loopback HTTP and a safety cap of
5,000 source records. It does not yet provide E1/E2 controlled rates,
time-distributed facility/sensor traffic or conflict injections.
