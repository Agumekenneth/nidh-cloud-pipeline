# M3 checkpoint: first end-to-end vaccination smoke test

**Date (student terminal):** 2026-11-22 (EAT; run output not independently re-executed by assistant)  
**Branch:** `milestone-3`  
**Status:** PASS — one sequential, synthetic-only end-to-end smoke test, **not** Milestone 3 completion and **not** Annex C D1 or E1–E6 evidence.

## Procedure / configuration

- Existing three-node RabbitMQ 4.3.8 cluster; isolated M3 `x-modulus-hash` exchange `nidh.m3.vaccination.partitions`.
- Three separate durable quorum queues `nidh.m3.vaccination.p{0,1,2}`. Earlier student `rabbitmq-queues quorum_status` output showed **3 live voters (one leader, two followers)** for each queue.
- Three-node local CockroachDB v26.2.12 and separate `nidh_m3` schema; FastAPI ingestion and Python worker running on the student Mac.
- Offline unit tests: **14 passed, one third-party deprecation warning**, before this integration test.
- Smoke command: `PYTHONPATH=prototype python prototype/integration/smoke_test.py`.
- Sequence: submit one new vaccination; retransmit the same UUID and payload; submit a new UUID for the same logical dose. The script generated a unique wholly synthetic child ID.

## Student-reported terminal evidence

**Synthetic identifiers:**

- Child `SYN-5521921341`
- Initial/replayed UUID `c1c8083c-807e-46e5-b314-3c97d222e475`
- Second UUID `4b8ded9c-6966-4fe6-8940-f73becd78d70`

**Producer publisher confirmations (single run, measured by FastAPI):**

| Submission | Confirmed | Reported elapsed |
|---|---|---:|
| Initial vaccination | Yes | 83.874 ms |
| Same-UUID retry | Yes | 131.465 ms |
| New UUID / same logical dose | Yes | 99.553 ms |

**Database outcomes polled by smoke script:**

- Canonical vaccinations = **1**
- Distinct submission receipts = **2**, outcomes `accepted=1`, `duplicate=1`
- Replay UUID inserted no additional receipt
- Both receipts reference the same canonical `dose_id`
- Conflicting-UUID audit rows = **0**
- Script result: `PASS: M3 API -> RabbitMQ quorum -> worker -> CockroachDB smoke test`

## Interpretation and limits

**Supported:** For this run, API publication confirmations completed, and the worker committed a canonical vaccination with deduplicated receipts to CockroachDB before the script's deadline.

**Not established:** 500-record batch behavior, sustained p95/p99 acknowledgement latency, zero-loss under abrupt crash, 20 repeated ACK-then-kill Annex C trials, concurrent write races, all required load/failure experiments E1–E6, DB failover during integrated processing, two enforced read roles, synthetic sensor/mocked SMS path, full reconciliation after drained queues, or a one-command cold start. Do **not** infer p95 from these three timings.

**Evidence provenance:** the values in this file are transcribed from the student's chat-shared Mac terminal output; the assistant did not execute on the student's host. Raw local Docker volumes and any user-side logs should be retained through the examination and removed only after the required panel/deletion process. Significant AI assistance must be disclosed in the milestone submission.
