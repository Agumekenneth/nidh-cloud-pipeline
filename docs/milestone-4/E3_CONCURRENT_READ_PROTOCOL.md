# E3 — Concurrent dashboard query experiment protocol

**State:** driver added; **not executed** or performance-verified on the student's Mac. E3 is still pending until a scored run and concurrent ingestion evidence exist.

## Annex A evaluation

- 200 virtual users for 600 seconds. Exactly 140 virtual users request the cached national summary; 60 request facility-level results. This is a 70/30 **user assignment**, and measured request proportions must be reported separately.
- Simultaneously, submit E1-rate vaccinations (611/k = 30.55/s) and sensors (53/k = 2.65/s) for 600 seconds using unused synthetic child IDs.
- Measure read request counts, successful read p50/p95/p99 by type, errors/timeouts, achieved request rate, ingestion ACK latency and error outcomes, queue depth and resource consumption during overlap.
- All successful reads write audit records. Do not infer concurrency from request count or confuse 200 user sessions with 200 simultaneous in-flight HTTP requests.
- Keep all data synthetic. Mock analyst credential belongs only in environment variables. Never paste into chat, save to evidence, or commit.
- A read HTTP 200 is not proof of successful ingestion persistence; reconcile E1 ingested UUIDs after all M3 queues drain. Do not claim global Annex C Lost/Phantom from scoped E1 reconciliation.
- E3's read-load driver will refuse to start with preexisting M3 backlog; launch the read driver **before** the concurrent E1 ingestion driver. If the queue guard stops the read driver early, report partial result and don't call it a full ten-minute E3 run.
- The read driver checks its analyst credentials against the API before execution, and requires local API mock role configuration. The API process must also have the same `NIDH_ANALYST_TOKEN` set.
- A one-off monitoring sampler run may exceed the load run by 30 seconds to capture recovery, and always writes a distinct file.
- E1 ingest generator can safely use an unused range such as `--child-offset 700000`, assuming the range was not used previously. Verify no collision before execution.

## Typical scored run sequence (three terminals)

1. Pull branch and verify presence of `prototype/generator/e3_reads.py`. Check read API role configuration, correct running API process, empty M3 queues, and free disk/memory.
2. Terminal 1: `PYTHONPATH=prototype python -m monitoring.e1_sampler --duration 630 --interval 5 --out evidence/raw/m4-e3-monitor.jsonl`
3. Terminal 2 (before ingestion): `PYTHONPATH=prototype python -m generator.e3_reads --execute`
4. Terminal 3 (immediately after reads begin): `PYTHONPATH=prototype python -m generator.e1_load --execute --duration 600 --repetition R1 --child-offset 700000`. Choose a **new run-specific output directory**, distinct from prior E1 runs.
5. Collect read and ingestion summaries, verify how much of the 600 seconds actually overlapped, allow queues to drain; perform run-scoped reconciliation for the new ingestion evidence directory.

**Execution caveat:** `R1` here denotes the workload runner's command-line label, **not** a fourth scored E1 baseline repetition. This is an E3-overlap ingestion run. Any early termination of E1 generator must be reported. The user must ensure sufficient overlap for a defensible E3.

**AI-use disclosure:** ChatGPT inspected the existing source and contributed the E3 driver/protocol. The student must review, test and disclose significant assistance in the examination submission.
