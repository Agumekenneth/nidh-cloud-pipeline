# Milestone 3 — Generator and controlled-sender offline tests

**Student terminal report:** 2026-11-22 (EAT).  
**Branch:** `milestone-3`.  
**State:** PASS — offline test suite only. No new live submission, publisher ACK, DB commit or reconciliation evidenced by this run.

## Student-reported commands and result

```sh
git pull --ff-only origin milestone-3
source prototype/.venv/bin/activate
PYTHONPATH=prototype python -m pytest -q \
  prototype/ingestion/tests \
  prototype/worker/tests \
  prototype/sensors/tests \
  prototype/read/tests \
  prototype/generator/tests
```

```text
.................................................. [100%]
50 passed, 1 warning in 3.13s
```

The reported warning is a `starlette.testclient` deprecation of the AnyIO `BlockingPortal` alias; this is not a test failure.

The prior generator-only sample on the same branch had already produced 10 wholly synthetic vaccination JSONL records averaging **1,024 bytes** and 10 synthetic sensor JSONL records averaging **100 bytes**, with 36 passing offline tests. This newer test suite adds mock-client checks for bounded localhost submission, same-UUID retry, sent/ACK event files, validation and refusal of incomplete positive responses.

## Limits and next gate

Mocked HTTP test responses are not actual RabbitMQ publisher confirmations, SQL commits, or Annex C durability evidence. After both the FastAPI server and vaccination worker restart using this branch's updated model, send the existing 10-record file, retain the sent/ACK logs and perform drained-queue CockroachDB reconciliation before attributing an end-to-end pass.

**Evidence provenance:** The figures are transcribed from the student's Mac terminal output. No testing was independently executed on the Mac by ChatGPT. Significant AI-generated code and guidance require explicit declaration to the examiner.
