# Milestone 3 — Monitoring offline verification

**Student-reported test date:** 2026-11-22 (EAT; exact time not separately recorded)  
**Branch:** `milestone-3`  
**State:** PASS — offline suite with new monitoring tests. Live monitoring snapshot not yet verified.

## Command

```bash
PYTHONPATH=prototype python -m pytest -q \
  prototype/ingestion/tests \
  prototype/worker/tests \
  prototype/sensors/tests \
  prototype/read/tests \
  prototype/generator/tests \
  prototype/monitoring/tests
```

Reported result: **57 passed, 1 warning in 5.20 seconds**. The warning was an AnyIO `BlockingPortal` third-party deprecation in Starlette's `testclient.py`, not a test failure.

## Interpretation

This verifies offline coverage for ingestion, workers, synthetic data, read access, role enforcement, monitoring recorder percentiles and a snapshot's failure handling, as exercised by the test suite.

**Not yet verified:** actual `GET /metrics/detailed` on a restarted live Uvicorn server; RabbitMQ management queue counts or CockroachDB counters retrieved by the monitoring snapshot; M4 throughput, latency targets or other fault experiments. The snapshot must exclude the three older `nidh.vaccination.p*` M2 queues, which still contained 61 pilot messages in the earlier inspection.

Evidence is transcribed from student-supplied terminal output, not executed by ChatGPT on the Mac. AI contributions must be declared in submitted milestones.
