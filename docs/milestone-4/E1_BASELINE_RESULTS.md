# Milestone 4 — E1 Baseline Results and Reconciliation

**Project:** National Immunization Data Hub (NIDH)  
**Course:** DSC3219 Cloud and Distributed Systems, Advent 2026  
**Experiment:** Annex A, E1, 600 seconds × three repetitions, scale divisor `k=20`  
**Date:** 23 November 2026  
**Status:** All three workload repetitions completed; all three passed **run-scoped** reconciliation. Resource-profile aggregation remains pending from preserved JSONL monitoring records.

## 1. Design and provenance

The precommitted test protocol is [E1_BASELINE_PROTOCOL.md](E1_BASELINE_PROTOCOL.md). The selected allowed scale divisor is 20 on a shared 16 GB Intel Mac host, with three RabbitMQ quorum-queue partitions for vaccinations, a separate sensor queue, three RabbitMQ nodes, and three CockroachDB nodes. All traffic was synthetic. The prescribed input rates at this scale are 611/20 = **30.55 vaccinations/s** and 53/20 = **2.65 sensors/s** for each 600-second repetition, corresponding to **18,330 vaccinations** and **1,590 sensor readings** per run.

The load client confirms RabbitMQ publisher acknowledgement of the submission, **not** CockroachDB persistence. Database completion was verified separately only after draining all four M3 queues. Run-scoped reconciliation and global Annex C reconciliation are different claims.

All three workload manifests report commit `1d6ed6f60867e3f41e0cc1e25ff8fa0a952688fa` (verify each locally before final submission), macOS 13.7.8 x86_64, and Python 3.12.5.

## 2. Workload and acknowledgement measurements

| Metric | E1-R1 | E1-R2 | E1-R3 |
|---|---:|---:|---:|
| Duration target (s) | 600 | 600 | 600 |
| Measured client elapsed time (s) | 599.836 | 600.031 | 599.997 |
| Vaccinations sent / publisher-ACKed | 18,330 / 18,330 | 18,330 / 18,330 | 18,330 / 18,330 |
| Sensors sent / publisher-ACKed | 1,590 / 1,590 | 1,590 / 1,590 | 1,590 / 1,590 |
| Vaccination ACK rate (records/s) | 30.558 | 30.548 | 30.550 |
| Sensor ACK rate (readings/s) | 2.651 | 2.650 | 2.650 |
| Vaccination ACK p50 (ms) | 183.792 | 314.104 | 172.142 |
| Vaccination ACK p95 (ms) | 467.482 | 1,842.850 | 448.376 |
| Vaccination ACK p99 (ms) | 1,293.436 | 2,939.761 | 1,008.682 |
| Sensor ACK p50 (ms) | 69.845 | 116.341 | 62.413 |
| Sensor ACK p95 (ms) | 191.646 | 592.244 | 174.107 |
| Sensor ACK p99 (ms) | 420.092 | 1,011.039 | 367.867 |
| Client HTTP 4xx / 5xx / transport errors | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Run-scoped DB reconciliation | PASS | PASS | PASS |

Vaccination latency percentiles describe **HTTP batch acknowledgement** (1,833 batch samples per run), whereas sensor percentiles describe individual sensor request acknowledgements (1,590 samples per run). Acknowledgement latency is not end-to-end database-commit latency.

**Across the three runs:** 54,990 vaccination UUIDs and 4,770 sensor keys were acknowledged; all 59,760 were matched by the run-scoped database checks after drain. Run 2 vaccine ACK p95 was approximately 4 times the Run 1/3 value; ingestion-rate stability therefore must not be reported as latency stability.

## 3. Reconciliation results

For each of R1, R2, and R3, the saved reconciliation returned `passed_run_scoped=true` and `queue_drained=true`. The reconciler found 18,330 vaccination UUIDs with corresponding database receipts and 1,590 acknowledged sensor keys with corresponding database rows, per run. The following run-scoped issue counts were **zero in every repetition**: acknowledged vaccination UUIDs absent from DB, acknowledged sensor keys absent from DB, invalid/unlinked vaccination receipts, duplicate canonical vaccination doses, unattributed receipts **within the run-specific child-index range**, ACKs not sent, and duplicate ACK events.

**Scope limitation:** `global_annex_c_proven=false` in each report. The historical shared database was not exhaustively reconciled against all historical sent IDs. These checks cannot establish global Phantom=0 or replace the 20-trial D1 hard-kill durability test. Do not report global Annex C success from E1.

## 4. Observed queueing and worker availability

At R2 workload completion, 13,379 messages remained across the M3 queues, including 13,379 vaccination messages and zero sensor messages (observed queue breakdown: P0 4,358, P1 4,415, P2 4,606; verify sum from original snapshot). A separate 30-second read-only observation showed a net queue decrease of 338 vaccination messages, or **11.27/s**, well below the prescribed **30.55/s** vaccination ingress rate. This net drain is a point-in-time measurement, not a long-term DB commit benchmark.

The R2 vaccination worker later remained present as a Python process (PID 6190) but ceased consuming: RabbitMQ showed `consumers=0` for each M3 vaccination partition with **793 ready messages**, `unacknowledged=0`. The last displayed worker commit was at 12:11:39 local time. A controlled warm restart of the vaccination worker (replacement PID 19989) restored `consumers=1` on each vaccination partition, the messages drained, and R2 reconciled successfully without queue purging or volume reset. The root cause of consumer detachment is not yet established. This was an observed recovery incident, **not** the separately prescribed E4 fault injection or Annex C D1 test.

R3 workload finish initially left **6,035 outstanding messages** (vaccination queues P0 1,996; P1 2,033; P2 1,998; sensor queue 8). The backlog subsequently drained to zero; R3 passed the full run-scoped checks. The 600-second ingestion figure must not be presented as proof that the worker persisted all rows within the same 600 seconds.

## 5. Monitoring evidence and pending extraction

| Run | Monitoring evidence | Samples | Samples with recorded source errors |
|---|---|---:|---:|
| R1 | `evidence/raw/m4-monitor-5b78b4887f1f.jsonl` | 127 | 12 (CockroachDB read-only serialization conflicts) |
| R2 | `evidence/raw/m4-e1-r2-monitor.jsonl` | 127 | 0 |
| R3 | `evidence/raw/m4-e1-r3-monitor.jsonl` | 127 | 0 |

An additional prematurely interrupted R1 monitor file was retained separately and should **not** replace its 127-sample source. The R1 snapshot transient read errors were addressed before R2 using independent autocommit SELECT calls and serialization retry logic in monitoring; this was a monitoring change, not a demonstrated worker/database throughput optimization.

**Not yet extracted:** per-container CPU and memory peak and central tendency; sampled queue-depth maximum and backlog evolution; database counter deltas; total host RAM and background resource contention. These values must be calculated from the local saved JSONL before the E1 results are considered resource-profile complete. Do not fill this gap with assumed percentages.

## 6. Interpretation and next experiments

1. **Ingestion target met:** all runs achieved the target count and nominal acknowledgement throughput without client-visible transport or HTTP errors.
2. **Database-side lag observed:** messages were still queued after the load duration in at least R2 and R3, indicating a throughput limitation in downstream processing relative to ingress; the measured 11.27/s net-drain observation reinforces but does not fully characterize this limitation.
3. **Reliability limitation exposed:** the vaccination process can remain alive while RabbitMQ sees zero consumers; a restart restored consumption. Investigate connection/consumer recovery independently from throughput optimization.
4. **Run-scoped persistence verified:** all three runs passed scoped reconciliation after drain, despite the R2 worker interruption.
5. **Next work:** aggregate local monitoring JSONL, complete E1 charts/resource statistics, then execute E2–E6 and Annex C D1 as distinct experiments. Preserve `m3-prototype`, raw run evidence, and a stable baseline implementation for optimization comparisons.

## 7. Raw evidence index

- **R1 run:** `evidence/raw/m4-e1-r1-5e18cf18cbd1/` — `summary.jsonl`, `reconciliation.json`, ACK/sent logs.
- **R2 run:** `evidence/raw/m4-e1-r2-a788d878ecd1/` — `summary.jsonl`, `reconciliation.json`, ACK/sent logs.
- **R3 run:** `evidence/raw/m4-e1-r3-4ebea341d8a0/` — `summary.jsonl`, `reconciliation.json`, ACK/sent logs.
- **Worker log:** `evidence/raw/m3-runtime/vaccination.log` and RabbitMQ consumer-count CLI observations (save terminal transcripts separately).
- Raw evidence under `evidence/raw` is local/ignored and is **not** committed to GitHub by this document.

## 8. Source and AI-use disclosure

Primary source: Uganda Christian University, *DSC3219 Cloud and Distributed Systems: Advent 2026 Examination*, Annexes A–C (student-provided paper), and the NIDH recorded E1 results and reconciliation logs, 23 Nov. 2026.

**AI use:** ChatGPT assisted in designing the E1 protocol, implementing the generator/monitor/reconciler, interpreting console outputs, and drafting this baseline results summary. The student must review and disclose these contributions in the relevant examination submission. The report does not claim independently performed tests beyond the saved evidence.
