# Milestone 3 — post-recovery vaccination end-to-end smoke test

**Student execution date:** 2026-11-22 (EAT; exact command time not separately recorded)  
**Branch:** `milestone-3`  
**Status:** PASS — synthetic vaccination API → RabbitMQ publisher confirmation → vaccination worker → CockroachDB.

## Command

```bash
PYTHONPATH=prototype python prototype/integration/smoke_test.py
```

## Student-reported output

```text
Unique synthetic child: SYN-5652145956
First record UUID: c0ff0ffa-b6e2-4b4d-9045-f8ba303df68c
Second record UUID: 1bca170c-97d3-4a61-a46a-348768777f41
PASS: FastAPI /health reachable
PASS: RabbitMQ quorum publisher confirm — initial vaccination; ACK elapsed 391.938 ms
PASS: RabbitMQ quorum publisher confirm — same-UUID retry; ACK elapsed 146.504 ms
PASS: RabbitMQ quorum publisher confirm — second UUID for same logical dose; ACK elapsed 78.862 ms
Waiting for consumer to commit receipts in CockroachDB...
PASS: canonical vaccinations = 1
PASS: distinct submission receipts = 2 (accepted=1, duplicate=1)
PASS: replay UUID produced no extra receipt
PASS: both receipts reference the single canonical dose
PASS: conflicting-UUID audit rows = 0
PASS: M3 API -> RabbitMQ quorum -> worker -> CockroachDB smoke test
LIMIT: this is a sequential integration smoke test, not E1–E6 or D1.
```

## Interpretation

1. The local FastAPI ingestion route remained reachable after the RabbitMQ quorum OOM recovery and after running the warm-start script.
2. Three HTTP requests obtained positive broker publisher confirmations. Observed per-request producer-confirm elapsed times: **391.938 ms**, **146.504 ms**, **78.862 ms**. These are a sample of 3, not a valid sustained-load p95/p99.
3. The vaccination worker durably committed exactly **one** canonical logical dose and **two** UUID-keyed receipts (`accepted` and `duplicate`). An identical UUID+payload replay added no extra receipt. Both distinct UUID receipts reference the one canonical vaccination.
4. No UUID-payload conflict was recorded for these synthetic test records.

**Limitations:** The test was sequential and uses only one synthetic logical vaccination; it is not proof of full-system/20-run kill-durability, global Lost/Phantom invariants, sustained E1/E2, E3 concurrent read stress, or M4 E4/E5/E6. This does not establish the sensor path after this particular warm start (its startup and earlier sensor smoke were verified separately). Do not claim final M3 package/tag/video is done until confirmed.

**Provenance:** Values transcribed from the student-provided local terminal output; no independent remote execution by ChatGPT. Significant AI assistance with scripts and documents must be acknowledged in the exam's milestone submission.
