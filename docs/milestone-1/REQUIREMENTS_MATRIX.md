# Milestone 1 — requirements traceability matrix

> **DRAFT / NOT SUBMITTED.** Primary source: DSC3219 Advent 2026 exam paper, Parts A–C and Annexes A–C. All rows are *open* until verified by the student. The exam, not this checklist, is the authoritative specification.

## Mark-bearing M1 deliverables (20 marks)

| ID | Exact deliverable | Marks | Proposed evidence file / section | Acceptance check | State |
|---|---|---:|---|---|---|
| M1-01 | End-to-end data-flow diagram | 7 | `diagrams/01-end-to-end-dataflow.drawio`; final exported drawing pending | Offline tablets, SMS/USSD, sensors, separate streams, durability, processor, DB, alerts, reads, dashboard; normal and exception paths | OPEN |
| M1-02 | Deployment diagram with nodes, zones and replication | 6 | `diagrams/02-production-deployment.drawio`; final export pending | Physical failure domains, broker+DB replicas, quorum/leader behavior, backups/DR, load balancing, no undocumented SPOFs | OPEN |
| M1-03 | Failure table for all **five pilot failures**, with detect/tolerate/recover/verify, and **two annotated drawings** | 3 | `FAILURE_AND_TEST_MAP.md` + `diagrams/03-network-partition-failure.drawio`, `04-overload-failure.drawio` | Includes disk outage/planned shutdown, split-brain/clock drift, retry storm/sensor contention, duplicates/hot partitions, read/write interference | OPEN |
| M1-04 | Data model, **no more than one page** | 2 | `DATA_MODEL_ONE_PAGE.md` candidate (print page count and approval pending) | Record identities, fields, indexes, uniqueness, version/conflicts, partition keys, aggregate and sensor models | OPEN |
| M1-05 | Capacity estimate with workings, **no more than one page** | 1 | `CAPACITY_ONE_PAGE.md` candidate (print page count pending) | Shows rates, burst, storage assumptions, replicas, overhead and headroom | OPEN |
| M1-06 | Exact acknowledgement stage and disaster-recovery summary | 1 | `ACKNOWLEDGEMENT_AND_DR_SUMMARY.md`; supporting `AVAILABILITY_AND_DR_WORKSHEET.md` | Acknowledgement after a named durable step; single fault RPO=0/RTO<=30 min; regional RPO<=5 min/RTO<=4 h (design only) | OPEN |
| M1-07 | Written justification **<=4 pages** (diagrams/failure table/calculation appendices excluded) | supporting | `TECHNICAL_JUSTIFICATION_DRAFT.md` for independent student revision | Every selection explained with distributed-systems principles and IEEE citations; within limit | OPEN |

## Draft pack index

See [SUBMISSION_PACK_INDEX.md](SUBMISSION_PACK_INDEX.md). The existence of a file is **not** verified completion; actual page counts, correct technology semantics, and student approval are pending.

## Cross-cutting design obligations from Part A / M1 instructions

| ID | Required consideration | What the submission must state or show | Verification approach |
|---|---|---|---|
| RES-01 | 3,200 facilities; offline-first; 70% (2,240) sync up to 500 each | Local store, delayed resend, stable record IDs, batch semantics | Offline/resync scenario and load model |
| RES-02 | Two traffic classes | 500,000 vaccinations/day and 3,200 sensors/minute = 4,608,000 readings/day; isolate sensors | Independent queue/channel and monitoring |
| RES-03 | Campaign peak | 1.1m records/30 minutes; 5/15/10-minute ramp/plateau/decay; plateau ~815 records/s | Explicit arrival-rate calculations |
| RES-04 | Concurrent reads | 600 normal dashboard users; 20,000 public + 500 analysts surge | Read segregation, cache/aggregates, analyst isolation |
| RES-05 | Latency and freshness | Ingestion ACK p95 <=500 ms, dashboard query p95 <=2 s, visibility <=60 s | Definition of what is measured and design mechanisms |
| RES-06 | High availability | 99.95% ingestion; 99.9% dashboards/APIs | Mathematical availability estimate and assumptions |
| RES-07 | Durability/recovery | RPO=0 for acknowledged records on **single-node/zone failure**, RTO<=30 min | Exactly named durable commit stage; D1 and E4 plan |
| RES-08 | Regional disaster recovery | RPO<=5 min, RTO<=4 h; **design only**, not prototype test | Separate recovery strategy with region/backup assumptions |
| RES-09 | Faults | Crash, slow node, partitions, reorder, lost/replayed, poison messages, clock drift | Failure detector, heartbeat, DLQ/reject, timestamps, consensus |
| RES-10 | Overload | Buffering, back-pressure, rate limit, load shedding, autoscale, exponential backoff+jitter | Queue and API flow-control rules |
| RES-11 | Concurrent writes | Idempotency, duplicate dose prevention, concurrent edits, ordering, partition hotspot | PK/unique keys, version/CAS or serializable transaction; shard-key argument |
| RES-12 | Datastore semantics | Replication, consistency, partitioning, transaction scope, CAP/PACELC | Actual mechanism; **do not** apply R+W>N unless selected store is quorum-based in that sense |
| RES-13 | Multi-user fetch | Read replicas, caching, pre-aggregated/materialised views, pagination | Read routing diagram and isolation claims |
| RES-14 | Planned maintenance | Rolling/blue-green upgrades with no full shutdown | Maintenance/failover sequence |
| RES-15 | Data protection | Encryption in transit and at rest, RBAC, audit, hosting choice | Threat/privacy note and end-to-end boundaries |
| RES-16 | Monthly cost | <=USD 8,000 recurring infrastructure | M2 priced cost model with dated vendor sources |
| RES-17 | Evidence integrity | Mark numerical values Measured / Calculated / Assumed | Audit each table, chart and calculation |

## M3/M4 requirements to anticipate **during** M1

| ID | Non-negotiable implementation/test condition |
|---|---|
| TEST-01 | At least **3 logical messaging partitions** and **2 independently stoppable replicated broker nodes** (or eligible managed multi-zone queue). Partitions alone are not replication. |
| TEST-02 | Replicated distributed database of **at least 3 nodes**, partitioning by justified key, stated consistency. |
| TEST-03 | Synthetic generator per Annex B; record_id UUID v4, child_id SYN- followed by 10 digits; IDs/facility fields per schema; 1 KB vaccine / ~120-byte sensor. |
| TEST-04 | Two enforced read roles, read audit; mock credentials; mock SMS gateway **must never send real SMS**. |
| TEST-05 | Annex A scale divisor k in {20,10,5,2,1}; E1 uses **611/k vaccine records/s**, not 6/k; 3 x 10-minute baseline runs. |
| TEST-06 | E2 specified burst/step-stress; E3 200 virtual users; E4 >=3 faults including F1 or F5; E5 rolling restart; E6 3% replay, 100 conflicts, 500-row batch replay x3. |
| TEST-07 | Annex C append-only sent and ACK logs, reconcile to DB after draining, Lost=0, Phantom=0, logical duplicates=0; **20** acknowledged-record kill/recovery trials; log commands. |
| TEST-08 | Supervised cold start, 3-minute baseline, examiner-chosen fault and reconciliation; no AI during session. |
| TEST-09 | Secure deletion and signed declaration after panel; original individual work, third-party and AI-use disclosures. |

## Open review questions (do not invent answers)

- Exact Moodle Day 1 and personal supervised slot?
- Actual Mac specifications: logical/physical cores, RAM, available disk, Docker allocation?
- Which replicated broker and database demonstrably fit that machine?
- How does a whole 500-record batch receive one unambiguous durable ACK?
- How are two different record UUIDs for the *same logical dose* handled without losing edit history?
- What is the recovery source if the database fails after an ACK but the broker was durable?
- Which operations are truly allowed on the minority side of a network partition?
- Which sources verify the selected platform's consistency, licensing, costs and encryption?
