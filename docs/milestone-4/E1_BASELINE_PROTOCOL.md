# Milestone 4 — E1 baseline experiment protocol (pre-execution)

**Course:** DSC3219 Cloud and Distributed Systems (Advent 2026)  
**Project:** National Immunization Data Hub (NIDH)  
**Status:** Planned protocol, **not measured results**. Source: University examination paper, Annex A §§A1–A3 and Annex C [1].

## 1. Scale selection and calculations

**Selected scale divisor (Assumed/planned):** `k = 20`, an allowed value in Annex A, motivated by the student's 16 GB Mac and prior RabbitMQ OOM incident. All Docker nodes share this host; no cross-host resilience claim is made.

| Quantity | Calculation | Value / evidence label |
|---|---|---|
| Simulated facilities and sensors | `3200 / 20` | **Calculated: 160** of each |
| Simulated syncing tablets | `2240 / 20` | **Calculated: 112** |
| Vaccination ingress rate | `611 / 20` | **Calculated target: 30.55 records/s** |
| Sensor ingress rate | `53 / 20` | **Calculated target: 2.65 readings/s** |
| E1 duration per repetition | Annex A | **Required: 600 seconds** |
| Vaccination count per repetition | `30.55 * 600` | **Calculated target: 18,330 records** |
| Sensor count per repetition | `2.65 * 600` | **Calculated target: 1,590 readings** |
| E1 repetitions | Annex A | **Required: three independent runs** |
| Vaccination count for three runs | `18,330 * 3` | **Calculated planned: 54,990** |
| Sensor count for three runs | `1,590 * 3` | **Calculated planned: 4,770** |

**Not yet known:** achieved throughput, latency, errors, host/container CPU and memory, queue depth, database commit delay, and whether CockroachDB's unlicensed multi-node grace/throttling affects performance. All such values must be labeled **Measured** only after capture.

## 2. Workload and observability

- Workload consists exclusively of Annex B synthetic, `SYN-`-prefixed records. Use 160 facility IDs and synthetic sensor identities.
- Vaccination records must retain UUIDv4 idempotency keys across retries and carry approximately 1 KB payloads; sensor readings approximately 120 bytes.
- Rate-limit submission by monotonic clock rather than sending the full workload at once. Use bounded HTTP concurrency, explicit timeouts, logged attempts, backoff, and error counters.
- Log each attempted `record_id` **before** submission; log ACK only if HTTP response positively confirms the entire batch, UUID set, and `rabbitmq_quorum_publisher_confirm` stage. Raw evidence under ignored `evidence/raw/m4-e1-*/`, never overwriting a prior run.
- Capture observed vaccination ACK latency distribution p50/p95/p99 (with units and sample count), throughput, error status and timeout/ambiguous outcomes, sensor acceptance, CPU/memory for the Mac and six NIDH containers, API counters and time-series queue depth/lag. Broker publisher ACK is not a CockroachDB commit.
- Record host configuration, Python/container versions, exact git commit, start/end UTC, configuration and scale divisor; preserve individual repetitions for spread comparisons.
- Between repetitions, allow queues to drain without purging. Compare **run-specific** sent and ACK IDs to committed database receipts and canonical doses. Annex C requires Lost, Phantom and logical duplicate checks; historical M3 records must not be incorrectly counted as E1 phantoms.
- Report three independent E1 runs, distribution/spread, targets versus **measured** achieved load, interference from any unrelated containers, and explicit caveats.

## 3. Pre-run safety gates

1. Use the existing `milestone-4` branch; preserve the fixed `m3-prototype` tag.
2. Verify available Mac free memory/disk, current RabbitMQ quorum membership and CockroachDB liveness. No volume reset, queue purge, `docker compose down -v`, or changes to Loyce Dairies/Floci.
3. Confirm workers and API are running and configured for the NIDH synthetic environment; secrets remain in ignored local files.
4. **CockroachDB v26.2.12 has no enterprise key configured** (observed). Check whether licence-induced throttling is occurring and disclose its possible confounding effect. An academic licence is not required by the examination paper, but vendor licence conditions still apply.
5. Implement and inspect a dedicated rate-controlled M4 load driver and run-scoped full Annex C reconciliation before executing E1. The existing `prototype/generator/submit.py` explicitly states it is *not a load generator* and has a 5,000-record safety cap.
6. Begin with a small, separately identified dry-run only after review of the new load runner; do not count a smoke test as any of the three required 10-minute E1 repetitions.

## 4. Reporting template

| Run | Attempted vaccination UUIDs | ACK UUIDs | DB receipts | Lost | Phantom | Logical duplicates | Achieved vaccination/s | Achieved sensor/s | ACK p50/p95/p99 ms | HTTP error rate | Peak memory |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| E1-R1 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| E1-R2 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| E1-R3 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |

Do not interpret three prior M3 smoke-test ACK times as E1 percentiles. Do not proceed with fault injection until E1 baseline logging and reconciliation are established.

## References — IEEE format

[1] Uganda Christian University, *DSC3219 Cloud and Distributed Systems: Advent 2026 Examination*, Parts A–C and Annexes A–C, 2026. Original paper provided by student.

[2] RabbitMQ, “Quorum Queues,” *RabbitMQ Documentation*. [Online]. Available: https://www.rabbitmq.com/docs/quorum-queues. [Accessed: Nov. 23, 2026].

[3] Cockroach Labs, “Licensing FAQs,” *CockroachDB v26.2 Documentation*. [Online]. Available: https://www.cockroachlabs.com/docs/v26.2/licensing-faqs. [Accessed: Nov. 23, 2026].

**AI-use:** ChatGPT helped draft this protocol, calculate scaled rates, and inspect the existing source files. The student must review the protocol and disclose significant assistance in the milestone submission under Part C.
