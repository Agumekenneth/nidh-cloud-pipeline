# Milestone 4 — Execution Results, Reconciliation and Scaling Model

**Project:** National Immunisation Data Hub (NIDH)  
**Course:** DSC3219 Cloud and Distributed Systems — Uganda Christian University, Advent 2026  
**Evidence cut-off:** 23 November 2026  
**Scale divisor:** `k = 20` (allowed under Annex A; 16 GB shared Intel MacBook, local Docker Compose)  
**Status:** Evidence-based draft for student verification and examination submission; **not** a blanket declaration that every test specification was fully satisfied.

## Executive summary

The prototype comprises a local FastAPI ingestion service, a three-node RabbitMQ cluster with three vaccination quorum partitions and a separate sensor queue, a Python vaccination processor and sensor worker, a three-node CockroachDB cluster, and read/dashboard services. Records and sensors were **wholly synthetic**. The API acknowledges vaccination submissions following RabbitMQ quorum publisher confirmation, **not** SQL commit. Database integrity is assessed separately after queue drain.

**Measured:** All three complete E1 baseline runs acknowledged 18,330 vaccinations and 1,590 sensor readings over approximately 600 seconds each, and all passed run-scoped reconciliation. Throughput was stable at approximately 30.55 vaccination acknowledgements/s, but the vaccination HTTP batch-ACK p95 exceeded the 500 ms target in E1-R2 (1,842.850 ms). Queued vaccination records required later processing; published ACK throughput is not demonstrated sustained database-commit throughput.

**Measured:** E2 campaign and 2×/3× step-stress workloads stopped early at queue-depth or client-task-backlog safety guards. E3's 200-user read load yielded 705 successes / 5,183 attempts (13.602%), with successful-query p95 latencies exceeding the 2-second objective.

**Measured:** E4-F1, F2 and F6 were exercised. E5 planned RabbitMQ rolling restart maintained 19,920/19,920 client acknowledgements and subsequently reconciled every acknowledged record. E6 duplicate/replay/conflicting-submission checks passed in its tested scope, although it did not implement a genuine concurrent-edit API. Annex C D1 completed 20/20 acknowledged-ingress-node SIGKILL trials with 20/20 records recovered.

**Conclusion:** In the tested conditions, acknowledged-record durability and run-scoped idempotency were stronger than throughput, read-path latency, automatic recovery and national-scale capacity. Unmet targets and methodological gaps are retained below, not erased by a successful reconciliation.

## 1. Methods and measurement conventions

- **Given (exam):** national burst/campaign plateau approximately 815 vaccinations/s; campaign mean approximately 611/s; sensor stream approximately 53/s; dashboard query p95 ≤2 s; vaccination ACK p95 ≤500 ms; Annex A E1/E2/E3/E4/E5/E6 and Annex C D1 tests [1].
- **Calculated:** with `k=20`, E1 workload = `611/20=30.55` vaccination records/s and `53/20=2.65` sensor readings/s, over 600 s: 18,330 and 1,590 respectively. E2 scaled nominal plateau = 40.75/s, stress stages = 81.50/s and 122.25/s; full campaign volume = 55,000 records.
- **Measured:** count, elapsed time, acknowledgement percentiles and recorded errors are read from the experiment summaries listed in §9. The p95 vaccination ACK metric is for *HTTP batch requests*, not individual-row SQL commits. Percentiles over successful dashboard queries exclude failed/time-out requests.
- **Data-integrity method:** append-only sent and ACK evidence; queue drain; UUID receipts and logical-dose uniqueness checks. A `passed_run_scoped=true` result **does not prove global historical Phantom=0**. API publisher ACK and SQL persistence are deliberately distinct stages.
- **Host limitation:** all nominally replicated RabbitMQ and CockroachDB nodes run on one Mac; simulated node failures do not demonstrate availability-zone or physical-host tolerance.

## 2. E1 — Three ten-minute baseline runs

| Measured metric | R1 | R2 | R3 |
|---|---:|---:|---:|
| Elapsed seconds | 599.836 | 600.031 | 599.997 |
| Vaccinations sent/ACKed | 18,330 / 18,330 | 18,330 / 18,330 | 18,330 / 18,330 |
| Sensor readings sent/ACKed | 1,590 / 1,590 | 1,590 / 1,590 | 1,590 / 1,590 |
| Vaccination ACK rate (records/s) | 30.558 | 30.548 | 30.550 |
| Vaccination HTTP batch ACK p50/p95/p99 (ms) | 183.792 / 467.482 / 1,293.436 | 314.104 / 1,842.850 / 2,939.761 | 172.142 / 448.376 / 1,008.682 |
| Sensor HTTP ACK p50/p95/p99 (ms) | 69.845 / 191.646 / 420.092 | 116.341 / 592.244 / 1,011.039 | 62.413 / 174.107 / 367.867 |
| HTTP 4xx / 5xx / transport errors | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Run-scoped DB reconciliation | PASS | PASS | PASS |

**Calculated:** arithmetic mean of the three observed vaccination ACK rates is `(30.558+30.548+30.550)/3 = 30.552` records/s; observed spread = 30.548–30.558 records/s. Two of three repetitions met 500 ms vaccination ACK p95; R2 failed that latency target by a substantial margin. Across E1, 54,990 vaccination UUIDs and 4,770 sensor keys were acknowledged and later accounted for by the scoped checks.

**Measured limitation:** E1-R2 had 13,379 queued messages at load finish, and E1-R3 had 6,035 outstanding; delayed database persistence must not be counted as contemporaneous with the 600-second ACK test. An earlier R2 processor consumer detachment required intervention. E1 resource/queue time series and CPU sampling anomalies are documented separately in [2]; in particular, R3 two implausibly high RabbitMQ CPU readings must not be treated as validated capacity measurements.

## 3. E2 — Campaign, saturation and step-stress

| Measured test | Planned duration | Actual elapsed | ACKed vaccinations | Observed ACK rate | HTTP batch ACK p95 | Termination reason |
|---|---:|---:|---:|---:|---:|---|
| Campaign burst | 1,800 s | 701.528 s | 22,460 | 32.016/s | 929.762 ms | `queue_depth_safety_guard` |
| 2× plateau | 300 s | 23.669 s | 1,670 | 70.557/s | 2,085.197 ms | `client_task_backlog_guard` |
| 3× plateau | 300 s | 138.718 s | 16,890 | 121.757/s | 514.770 ms | `queue_depth_safety_guard` |

**Measured:** the 12.158-second campaign rehearsal acknowledged 489 records (40.222/s), but was not a full-scored campaign run. All displayed E2 submissions were confirmed without reported HTTP 4xx, 5xx or transport failures, and the partial run-scoped reconciliation reports passed after drainage.

**Interpretation:** the campaign and 3× stops demonstrate growing backlog / a configured protection threshold; the 2× stop demonstrates a client-side pending-task protection threshold. Neither guard establishes the hardware's precise saturation point. The 121.757/s result is a **short-run publisher ACK observation**, **not** sustainable SQL write throughput and **not** a per-node benchmark. The prescribed 30-minute campaign and two 5-minute stress phases were **not completed**; mark this a test-profile deviation, not a pass.

## 4. E3 — Concurrent users, read contention and optimisation

**Measured:** 200 concurrent virtual dashboard users for approximately 614.975 seconds, yielding 5,183 requests: **705 successful** and **4,478 failed** (13.602% success). Request mix in the saved summary: 3,661 summary requests and 1,522 facility requests (about 70.6% / 29.4%). Timeout setting: 15 seconds. Successful-query p95 was **13,213.876 ms** for national summaries and **13,638.382 ms** for facility queries, versus the **given** 2,000 ms target. Because percentiles exclude failures, actual user experience was worse than these successful-query metrics alone imply. E1-ingestion overlap was attempted but did not complete its full prescribed simultaneous workload; therefore a clean quantitative *effect on write latency* cannot be established from this run.

**Optimisation — newly measured SQL access-path comparison (23 Nov 2026):** the live CockroachDB index `vaccinations_facility_district_idx` exists, the representative `EXPLAIN` plan selects it, and a reproducible migration is now committed at `prototype/db/m4_facility_district_index.sql`. A subsequent **read-only, 12-repetition-per-path** comparison on the existing indexed database used the same `facility_id='F0001'` and `district_id='D001'` parameters for `FORCE_INDEX=vaccinations_facility_district_idx` versus `FORCE_INDEX=vaccinations_pkey`. The *student-reported new local benchmark* produced **median 44.255 ms indexed vs 3,037.934 ms primary scan** and **p95 455.762 ms indexed vs 4,673.715 ms primary scan**. **Calculated:** approximately **68.65×** lower median access time ratio (98.54% median latency reduction). These are **current indexed-plan vs forced primary-scan measurements**, not a historical before-index run and **not** end-to-end E3/dashboard improvement. The complete 24 samples are saved locally at `evidence/raw/m4-optimisation-verification/benchmark.json` (not committed or directly inspected through GitHub). The earlier 432.576/7.270 ms figures remain uncorroborated and are **not** the figures used for this verified-procedure comparison. See [optimisation verification](OPTIMISATION_INDEX_VERIFICATION.md).

**Limitation:** extrapolating the read surge of **20,000 public viewers plus 500 analysts (given)** from a failed 200-user local experiment would not produce a defensible read-node estimate. Recommend cache/materialised-view analysis and repeat concurrent-load benchmarking before a numerical production read capacity claim.

## 5. E4 — Fault injection and recovery

| Fault | Observed test execution | Detection / recovery and integrity |
|---|---|---|
| **F1 — hard-stop DB node** | CockroachDB roach2 stop `2026-11-23 13:53:21 UTC`; restart initiated `13:53:53`. | Monitoring continued (133 samples, no source errors). Sensor worker, and later vaccination worker, needed **manual** restart after ambiguous DB/connection errors. Post-test queue backlog drained. **Measured run-scoped:** 18,330 vaccination receipts + 1,590 sensor records matched ACKs, zero identified missing acknowledged records. Exact fully operational recovery time was not captured. |
| **F2 — hard-stop broker node** | RabbitMQ rmq2 stop `14:40:20 UTC`; restart `14:40:52`. | Generator exited early on overload guard; 11,300 vaccination submissions (11,240 ACKed) and 981 sensor submissions (979 ACKed) were recorded. All 12,281 sent events were later accounted for in the database, including unACKed submissions; all ACKed records reconciled. Queue drain was later observed. This is **partial-duration** fault-workload evidence, not full steady-state compliance. |
| **F6 — restart API during burst** | API killed `15:13:59 UTC`, restarted `15:14:08`; health returned `15:14:11` (~12 seconds after kill initiation). | Monitor recorded an API `URLError` at `15:14:02`, consistent with deliberate outage. Baseline+burst sent 19,246 vaccinations / 1,670 sensors; **18,516 vaccinations / 1,608 sensors ACKed and persisted**. **730 vaccinations and 62 sensors lacked client ACKs and had no matching DB records**; these require client retry and must not be called acknowledged loss. Queues drained by `15:50:18`; both ACK-scoped reconciliation reports passed. |

**Interpretation:** The three selected faults satisfy the count and include F1, but measurement/automation limitations remain: F1 lacked automatic worker recovery and precise RTO; F2 ended early; F6 had unconfirmed, non-persisted submissions and a lengthy downstream drain. Fault command/restart timestamps are **not** equivalent to proven full service recovery times.

## 6. E5 — Planned maintenance under baseline ingestion

**Measured:** a 600-second E1-rate synthetic workload ran from `16:00:48 UTC` while RabbitMQ rmq2 was gracefully stopped (`16:05:48` initiation; `16:05:50` stopped) and restarted (`16:06:20` initiated; command completed `16:06:21`). Load and monitor exited with code 0. All **18,330/18,330 vaccination** and **1,590/1,590 sensor** events received client publisher confirmations; transport errors and HTTP 5xx both 0; 128 monitoring samples had zero source errors.

The vaccination backlog remained substantial after the load ended: 9,449 outstanding at `16:25:06 UTC`, progressively decreasing to zero at `16:49:12`. The subsequent run-scoped SQL reconciliation found all 18,330 vaccination receipts and 1,590 sensor records, no duplicate logical doses, and no acknowledged loss. A later `start_m3.sh status` verified all three RabbitMQ nodes healthy and three voters/one leader per queue. **Conclusion:** ingestion ACK availability survived the planned node restart; **end-to-end processing latency/catch-up did not meet a near-real-time interpretation**.

## 7. E6 — Replays, idempotency and conflicts

**Measured:** 309 publisher-confirmed HTTP requests carrying 3,232 vaccination submission events and **1,701 unique record UUIDs**. Test structure: 100 original batches of 10 with 3 of the batches replayed once (3%); one original 500-record batch with three replays; 100 pairs of competing submissions with distinct UUIDs but identical logical dose keys; and one repeated UUID with altered immutable payload.

After all four queues drained, SQL verified **1,701 receipts**: 1,601 `accepted`, 100 `duplicate`; **1,601 canonical vaccinations**; one append-only UUID/payload-conflict audit entry; no missing UUID receipts; and no logical duplicate canonical doses. All 12 saved E6 reconciliation checks passed.

**Requirement qualification:** 100 *concurrent conflicting submissions* tested the logical-dose first-commit-wins/duplicate policy. There is **no implemented edit endpoint with two concurrent updates per child**, so Annex A's literal “100 children receive two concurrent edits” and an edit-resolution final-state comparison have **not been demonstrated**. Do not claim complete E6 edit compliance. The current policy preserves the initial accepted canonical dose and records competing same-key, different-UUID submissions as duplicates; same-UUID/different-payload reuse is audited without overwriting the prior receipt.

## 8. Annex C D1 — Acknowledged durability

**Measured:** 20 independent one-record batches were publisher-ACKed, followed by 20 RabbitMQ **ingress node rmq1 SIGKILL** operations and subsequent restores. All **20/20** trial receipts were found with accepted outcomes; final scoped checks `acknowledged_loss_zero`, `phantom_zero`, `logical_duplicates_zero`, `canonical_doses_unique`, `twenty_receipts` and `queues_drained` were true. The final infrastructure check confirmed the vaccination processor running and all three broker/database nodes healthy.

ACK-to-**kill-command initiation**, measured after HTTP response and evidence logging, was **0.661 ms minimum, 0.960 ms median, 1.161 ms maximum**; it is not the Docker process's physical termination latency. The experiment consistently killed the **rmq1 ingress node**, not demonstrably the leader of each record's selected partition. D1's zero-phantom test covers only the dedicated `770000–770019` synthetic child-ID scope; global historical Phantom=0 remains unproven.

## 9. Scaling model and planning bounds

**Given:** national peak `P = 815` vaccination records/s, design target ACK p95 ≤500 ms, and national read-surge assumptions of 20,000 viewers plus 500 analysts [1].

**Measured, full local pipeline:** E1 average publisher acknowledgement throughput `C = 30.552` vaccinations/s. This is a **scaled input rate achieved by a complete local deployment**, not a measured independent broker-node, worker-node or DB-node saturation capacity.

**Assumed:** 30% spare headroom, ideal linear replication of **equivalent full-pipeline capacity units**, zero shared-resource contention, and unchanged processing/ACK latency (all unverified at national scale).

**Calculated illustrative estimate:**

```text
Effective ACK planning capacity per equivalent unit = C × (1 − 0.30)
                                                  ≈ 21.386 records/s
Equivalent capacity units ≈ ceil(815 / 21.386) = 39
```

The number **39 is NOT a justified count of physical database, broker or processing nodes**, nor a national deployment plan: it is the equivalent count under stated assumptions and the E1 publisher ACK metric. Since even a single local pipeline accumulated DB backlog at 30.55 incoming records/s, scaling its ACK rate alone cannot establish durable national throughput.

**Required before deployment-grade sizing:** isolate steady-state committed rows/s per worker/DB node, repeat across node counts under increasing load, measure broker leader/partition capacities, CPU/memory/network and tail latency, measure an actually sustainable processing rate, and benchmark cached/read-replica query capacity with the prescribed read surge. Apply an explicit headroom assumption separately to each service; account for quorum traffic, hot districts, cross-zone coordination and nonlinear overhead. There is no credible numerical dashboard node count from current E3 evidence.

## 10. Evidence index, reproducibility and outstanding submission checks

**Local evidence paths** (under `evidence/raw`; **ignored by Git and not uploaded by this report commit**):

| Test | Evidence |
|---|---|
| E1 R1/R2/R3 | `m4-e1-r1-5e18cf18cbd1/`, `m4-e1-r2-a788d878ecd1/`, `m4-e1-r3-4ebea341d8a0/` |
| E2 | `m4-e2-campaign-b0b4aefa0806/`, `m4-e2-stress2-1b7f4980dea0/`, `m4-e2-stress3-c899eb5a790a/` |
| E3 | `m4-e3-2b15bf8bf5a7/` |
| E4 | `m4-e4-f1/`, `m4-e4-f2/`, `m4-e4-f6/` |
| E5 | `m4-e5-rolling-restart/` |
| E6 | `m4-e6/` |
| D1 | `m4-annex-c-d1/` (including `reconciliation.json`, `events.jsonl`, `sent.jsonl`, `ack.jsonl` and `trial_results.jsonl`) |
| SQL optimisation | `m4-optimisation-verification/benchmark.json` (24 samples, summary; reported from terminal, kept locally) |

All listed paths are relative to `evidence/raw/`. This report transcribes **user-displayed local results** for E2–D1; the raw evidence was **not accessible to the GitHub connector** and was not independently re-executed by the report author. The committed E1 results document [2], exam specification [1] and repository implementation were checked. **Before Moodle submission:** audit each cited local file, archive raw evidence through the permitted submission channel, capture actual fault commands and exact SQL queries, retain and independently review the 24-sample SQL optimisation benchmark JSON, verify the actual E3 write-latency impact if evidence exists, and review the report personally. Do not commit credentials, private local `.env`, Docker volumes, or unreviewed generated datasets.

### Outstanding requirements / exceptions

1. **E2:** full ramp/plateau/decay and 5-minute step durations were not achieved because the recorded safety guards stopped the runs; measured guard-trigger limits are not precise saturation capacity.
2. **E3:** incomplete simultaneous E1 write workload; write-latency interference not fully quantified; national read target failed.
3. **E4:** F1 automatic recovery / exact RTO not demonstrated; F2 partial-duration safety stop; F6 uncertain submissions required retries and were not persisted.
4. **E6:** competing inserts are not two real concurrent edits; edit conflict policy and final states still need a compliant demonstration if required.
5. **Optimisation:** the index definition, query-plan selection and 12+12-sample indexed-versus-primary-scan comparison are documented; raw measurements exist only on the student's Mac and must be reviewed/archived before submission. A genuine *historical pre-index* benchmark and any post-index end-to-end 200-user E3 benchmark are **not** established. No further voluntary stress test is required for this documentation update.
6. **Scaling:** no verified per-node saturation capacity or credible national read-node count.
7. **Supervised execution:** an examiner-selected fault, 3-minute cold-start baseline and live recovery are independent of these local tests and must be performed in the assigned supervised slot.
8. **Security/deletion:** retain synthetic-only data, use mock SMS, and complete the Annex B signed deletion declaration within the specified period after the panel.

## 11. Student verification and AI-use declaration — draft for submission

**AI assistance used:** OpenAI ChatGPT (GPT-6), 23 November 2026, for extracting and comparing examination requirements, drafting experimental commands and Python runners, troubleshooting interpretation, checking run-scoped reconciliation conclusions, deriving capacity arithmetic, and drafting this Milestone 4 results report.

**Human responsibilities:** The student executed the local experiments, supplied their observed terminal output, must independently inspect the original saved logs, verify and understand all numbers, confirm the exact code/commit state, modify inaccuracies and defend the conclusions. AI-assisted interpretation is not an independent measurement or an authoritative source. **This declaration is a truthful draft to be reviewed and completed by the student** before upload, not a signed certification.

**References**

[1] Uganda Christian University, “DSC3219 Cloud and Distributed Systems — Advent 2026 Examination,” Parts A–C and Annexes A–C, student-provided examination paper, 2026.  
[2] NIDH repository, [`E1_BASELINE_RESULTS.md`](E1_BASELINE_RESULTS.md), 23 Nov. 2026.  
[3] NIDH repository, [`E2_BURST_PROTOCOL.md`](E2_BURST_PROTOCOL.md), 2026.  
[4] NIDH repository, implementation modules `prototype/ingestion/app.py`, `prototype/worker/processor.py`, `prototype/generator/e1_load.py` and `prototype/integration/reconcile_e1.py` (Milestone 4 branch).
