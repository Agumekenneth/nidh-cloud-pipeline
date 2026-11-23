# FINAL PROJECT REPORT — NATIONAL IMMUNISATION DATA HUB (NIDH)

**Project:** Designing, Building, and Stress-Testing a Reliable Cloud Data Pipeline for a National Immunization Hub  
**Course:** DSC3219 — Cloud and Distributed Systems, Advent 2026  
**Programme:** Bachelor of Science in Data Science and Analytics, Uganda Christian University  
**Assessment:** Milestone 5 — Individual Final Report  
**Author:** [Student to enter name and registration number]  
**Submission date:** [Confirm from Moodle]  
**Document status:** Comprehensive examination report **draft for student technical review and original conclusions**; evidence cut-off 23 November 2026.  
**Formatting requirement:** Trebuchet MS, 12 pt, 1.5 line spacing, justified paragraphs, IEEE references. The Markdown source is editable; apply these settings in the submitted DOCX/PDF.

> **Academic integrity:** This document is AI-assisted. Under Part C5 of the examination [1], the student must personally check every measurement against the local raw logs, revise the analysis/conclusions in their own words as necessary, and independently understand and defend the implementation. No AI use is permitted during supervised execution or panel questioning. This draft is **not** proof of submission or completion of an examination panel.

## Abstract

The proposed National Immunisation Data Hub addresses unreliable connectivity, duplicated vaccination submissions, competing edits, overloaded ingestion and heavy dashboard queries across approximately 3,200 facilities. This individual project designed and implemented a synthetic-data pipeline with Python/FastAPI ingestion, three hash-routed RabbitMQ vaccination quorum partitions and an independent sensor queue, at-least-once consumers, three-node CockroachDB storage, auditable submission receipts, and a role-scoped read API. Local experiments used the permitted `k=20` scale divisor on a resource-constrained Intel MacBook. Three complete ten-minute baseline runs confirmed approximately 30.55 vaccination publisher acknowledgements per second and zero run-scoped acknowledged-record losses after processing queues drained; however, one run missed the 500 ms p95 acknowledgement target. Campaign and stress experiments terminated early on explicit backlog guards. The 200-user dashboard experiment achieved 13.602% request success, exposing substantial read-path bottlenecks. Three fault scenarios and a planned RabbitMQ rolling restart were exercised. Duplicate/replay checks preserved logical-dose uniqueness within the tested scope, while 20/20 acknowledgement-followed-by-ingress-node-SIGKILL durability trials passed. A measured SQL access-path comparison reduced median latency from 3,037.934 ms for a forced primary-index scan to 44.255 ms using a facility/district secondary index; this result is specific to those SQL queries, not to the end-to-end dashboard. An illustrative, headroom-adjusted 39 equivalent full-pipeline-capacity units cannot be treated as physical node sizing. The project demonstrates useful durability and idempotency mechanisms while identifying incomplete test-profile compliance, downstream backlogs, partial automatic recovery and insufficient demonstrated read throughput.

**Keywords:** distributed systems, RabbitMQ quorum queues, CockroachDB, at-least-once delivery, idempotency, fault injection, reconciliation, capacity planning.

## Chapter 1 — Introduction

### 1.1 Background

The examination case [1] describes a proposed national service spanning approximately 3,200 health facilities across more than 140 districts. Offline tablets batch-sync vaccination events, low-connectivity clinics require SMS/USSD-style entry, and 3,200 fridge temperature sensors each send one reading per minute. An analytical and public read path must coexist with critical write traffic. The scenario's normal load is approximately 500,000 vaccination records per day and 4,608,000 sensor readings per day. During campaign evening synchronisation, as many as 1.1 million vaccination records may arrive in 30 minutes, with a prescribed nominal 815 records/s plateau.

These demands make a single database and synchronous upload-to-SQL pathway a poor resilience strategy. The earlier pilot described in the examination suffered disk-related downtime, planned-maintenance interruption, network split brain and clock skew, retry storms and sensor starvation, duplicate doses/hot districts, and read/write contention [1]. A replicated, buffered and observable system is required, with explicit failure and consistency semantics.

### 1.2 Problem statement

The problem addressed here is how to accept bursty vaccination submissions with an auditable acknowledgement boundary and correct duplicate/conflict handling while allowing independent failure, recovery and operational reads. Particular constraints are the single-node RPO=0 requirement **for acknowledged records**, the RTO≤30-minute target, local examination hardware, and the distinction between confirming queue durability and completing an SQL transaction.

### 1.3 Project objectives

1. Design a fault-aware end-to-end architecture covering the five pilot failures, including recovery and consistency policies.
2. Compare viable technologies and justify an operationally feasible prototype stack, with a distinct production deployment proposal.
3. Implement a reproducible synthetic-data ingestion, processing, replicated database, sensor and read pipeline.
4. Execute the Annex A E1–E6 experiments and Annex C reconciliation/durability checks, report measured constraints, and examine a specific optimisation.
5. Interpret scalability, security, cost and operating limitations without presenting a local single-host cluster as a production multi-zone deployment.

### 1.4 Scope, exclusions and measurement categories

**Implemented and tested:** local Docker RabbitMQ/CockroachDB infrastructure; Python API and workers; vaccination receipts, canonical doses and rejection/conflict storage; sensor ingestion; protected read endpoints/dashboard; experiment generators and monitoring.

**Design only / incomplete:** physical multi-availability-zone deployment, site disaster recovery, production licence/pricing procurement, full end-to-end TLS and at-rest controls, actual SMS delivery, automatic recovery of every worker failure, demonstrated 60-second dashboard freshness at overload, and fully compliant concurrent edits in E6.

The examination requires all quantitative statements to be marked **Given** (from [1]), **Measured** (from the student's experiment output), **Calculated** (derived) or **Assumed** (planning). Numbers are labelled accordingly in subsequent chapters.

## Chapter 2 — Requirements, Architecture and Technical Decisions

### 2.1 Workload and recovery requirements

| Characteristic | Classification | Value / design requirement |
|---|---|---|
| Normal vaccinations | Given [1] | ~500,000/day (~5.79/s calculated) |
| Sensors | Given [1] | 3,200/min, ~53.33/s calculated |
| Evening campaign | Given [1] | ~1.1m records/30 min, 815/s plateau |
| Launch-day reads | Given [1] | 20,000 public users + 500 analysts |
| Vaccination API ACK p95 | Given [1] | ≤500 ms |
| Dashboard query p95 | Given [1] | ≤2 seconds |
| Dashboard freshness | Given [1] | ≤60 seconds |
| Single node/zone fault | Given [1] | ACK-scoped RPO=0, full-service RTO≤30 min |
| Regional fault | Given [1] | Design-only RPO≤5 min, RTO≤4 hours |
| Availability | Given [1] | 99.95% ingestion, 99.9% dashboard |
| Infrastructure budget | Given [1] | ≤USD 8,000/month |

### 2.2 Implemented logical data flow

```text
Synthetic offline-style client / mock facility source
    |
    v
FastAPI ingestion and batch validation
    |
    | API HTTP success only after RabbitMQ quorum publisher confirmation
    v
RabbitMQ 3-node cluster
    |-- vaccination x-modulus-hash exchange
    |       |-- quorum partition p0 (three voters)
    |       |-- quorum partition p1 (three voters)
    |       '-- quorum partition p2 (three voters)
    '-- independent sensor-reading quorum queue
    |
    v
Vaccination consumer / sensor consumer (at-least-once)
    |
    | serializable SQL operations; RabbitMQ ACK after durable handling
    v
CockroachDB three-node cluster
    |-- canonical vaccination doses and UUID submission receipts
    |-- conflict audits and rejected messages
    |-- sensor readings and read-side aggregates
    '-- district/facility access indexes
    |
    v
FastAPI role-scoped reads, cache / minimal dashboard, read audit
```

The configured vaccination exchange uses `x-modulus-hash` to route to **three logical partitions** (p0–p2). Each is a RabbitMQ **quorum queue** with three voters. These are not three independent machines or availability zones: the containers and distributed SQL nodes shared the same local physical MacBook. RabbitMQ durability and leader-election claims apply only to a healthy quorum and the stated configuration, not arbitrary simultaneous failures [2], [3].

### 2.3 Acknowledgement boundary and consistency

The client creates a UUIDv4 `record_id` and retains it across retries. For a successful batch, the API returns success after confirmed publication to the configured replicated RabbitMQ quorum queue(s). This is the **client acknowledgement boundary**; it is **not** a claim that every vaccination has already been committed to CockroachDB. Uncertain client outcomes may still correspond to stored messages, so retries must preserve UUIDs.

The consumer checks payload validity and commits a canonical dose plus a corresponding durable UUID receipt using SQL transaction semantics; it acknowledges broker delivery only after durable handling. CockroachDB uses serializable transactions, range replication and database constraints. The uniqueness keys on `record_id` and `(child_id, vaccine_code, dose_no)` protect against duplicate submissions and duplicate *logical doses*. A different UUID submitting the same logical dose is not silently inserted as a second vaccination [4]. A reused UUID with a conflicting payload is audited. The demonstrated conflict behaviour is first accepted logical-dose wins, not a completed two-party edit-resolution service.

With three voters, normal majority operation tolerates loss of one broker/database replica within a replicated group, while a minority partition cannot safely commit independent writes. This avoids split-brain acceptance at the cost of reduced availability under some partitions; it does not eliminate all cross-component failure modes [5].

### 2.4 Failure-prevention mapping

| Pilot problem | Architecture mitigation | Experimental observation / outstanding limitation |
|---|---|---|
| Node failure and planned outage | Three-voter broker/DB replication, health checks, rolling restart | E4 F1/F2 and E5 tested; worker restart still sometimes manual |
| Partition and clock skew | Majority-only commits, server timestamp alongside device timestamp, drift checks | Replication/fault handling partially demonstrated; no separate clock-skew stress result asserted |
| Retry storms and sensor interference | Replicated buffering, back-pressure guards, separate sensor queue, bounded processing | E2 guards stopped overload safely; long queues still developed |
| Duplicate doses and hotspots | UUID receipts; unique child/vaccine/dose key; hash-routed partitions; secondary indexes | E6 12 checks passed; genuine concurrent-edit workflow not demonstrated |
| Dashboard/read-write interference | Role-specific read API, cache/aggregate path, facility-district index | E3 failed 2-second target; SQL index improved a narrow query access path |

### 2.5 Data protection and disaster recovery

The examination requires wholly synthetic data [1]. No real child, caregiver or health facility details should enter this prototype; SMS is mock-only. The application includes mock role-based access distinctions (e.g., district officer restricted to own district and national analyst with broader summary scope) and a read audit trail, as evidenced in Milestone 3 repository documents. The database was operated locally with `--insecure` for the lab, so this is **not evidence of end-to-end TLS or production encryption at rest**. A real deployment requires an authorised Ugandan health-data compliance assessment under the Data Protection and Privacy Act, 2019, encrypted client/service transport, managed keys, least-privilege credentials, documented hosting/residency and access audits [6].

The **production design** places independently replaceable API, broker and database instances across three availability zones and proposes continuous journal replication/checkpoints to an independent region, plus tested restore procedures. Regional recovery values remain **targets rather than observed results**. Backups without bounded replication lag do not establish a five-minute RPO.

## Chapter 3 — Technology Selection, Resources and Implementation

### 3.1 Stack selection and alternatives

| Layer | Selected implementation | Reason and principal alternative |
|---|---|---|
| API and validation | Python 3.12, FastAPI/Pydantic | Shared language with testing and workers; Express/Node.js considered |
| Messaging | RabbitMQ 4.3.8, three quorum partitions + sensor queue | Replicated publisher confirmations and observable node failure; Kafka considered |
| Operational database | CockroachDB v26.2.12, three nodes | Serializable SQL transactions, unique constraints and UUID receipts; CouchDB considered |
| Processing | Python vaccination and sensor consumers | Explicit at-least-once handling; larger processing frameworks unnecessary locally |
| Read service | FastAPI, HTML/JS dashboard, cache and SQL aggregate paths | Scoped routes and auditability; Streamlit considered |
| Orchestration | Docker Compose and host Python processes | Reproducibility and modest local requirements; Kubernetes considered |
| Monitoring | Structured JSONL, HTTP health, Docker/queue metrics | Direct experiment evidence with low overhead |

RabbitMQ requires replication/confirmation configuration; merely having three queues is insufficient. CockroachDB's commercial licensing implications for a governmental production deployment remain unresolved and can invalidate the preliminary budget; the academic local experiment is not proof of commercial eligibility. Container and dependency licensing/provenance are tracked in `THIRD_PARTY.md`.

### 3.2 Local test environment and reproducibility

**Measured/student-reported host:** Intel MacBook Pro with two physical CPU cores, four logical threads, 16 GB physical RAM and approximately 7.66 GiB assigned to Docker. This is below the Annex A four-*physical*-core reference environment; accordingly the permitted **k=20** divisor was used. Three broker containers and three database containers were run independently stoppable within the same Docker host; this satisfies a logical test structure but leaves the common host as a single physical failure domain.

The repository includes `prototype/start_m3.sh`. Running `bash prototype/start_m3.sh status` checks three RabbitMQ nodes, three CockroachDB nodes, queue voters/leaders, database schema and API health without changing services. The warm-start operation uses existing local volumes and relies on a pre-initialised synthetic environment; it is **not** a complete fresh-clone installation. The `m3-prototype` tag freezes the Milestone 3 baseline. Later experiments and fixes live in subsequent commits.

### 3.3 Schema, idempotency and audit

The principal SQL table `vaccinations` stores `dose_id`, `first_record_id`, `child_id`, `vaccine_code`, `dose_no`, `facility_id`, `district_id`, batch/device metadata and timestamps. `submission_receipts` maps each unique submitted `record_id` to accepted, duplicate or rejected outcome and optionally a canonical dose. Separate tables capture conflicting UUID payload reuse and malformed/rejected messages. The `vaccination_logical_dose_unique` constraint prevents two canonical rows for the same child, vaccine and dose number.

A secondary index `vaccinations_facility_district_idx (facility_id, district_id)` is committed in `prototype/db/m4_facility_district_index.sql` as a repeatable, idempotent schema addition. Its purpose and measured SQL effects are discussed in §4.7.

### 3.4 Production deployment and cost scenario

The Milestone 2 comparative design evaluated 15 infrastructure categories, including three broker VMs, three distributed SQL VMs, three API VMs, three worker VMs, read/cache nodes, monitoring, storage, backups, traffic, NAT/load balancers, security and disaster recovery. **Assumed** regional prices for AWS Cape Town produced a **calculated conditional total of USD 7,100/month**, leaving USD 900/month or 11.25% against the USD 8,000 ceiling. This is **not a verified provider quotation**: actual CockroachDB government licensing alone could consume or exceed the remaining headroom, and network/hosting/legal constraints could change. The budget therefore cannot be declared production-compliant without procurement quotes and updated capacity estimates.

## Chapter 4 — Experimental Methodology and Findings

### 4.1 Protocol and metrics

Annex A [1] calls for E1 through E6 and Annex C record reconciliation. Experiments were run with **synthetic records**, append-only attempted/acknowledged UUID logs and unique evidence directories under `evidence/raw/`. The queue was drained before each final scope reconciliation. For throughput, report *publisher acknowledgements per second* separately from durable database processing; latency percentiles describe HTTP acknowledgement, not SQL commit. Read load uses 200 concurrent virtual users and approximately 70% hot summary queries/30% facility queries.

The mandatory reconciliation definitions are: **Lost** = client-acknowledged IDs absent from DB; **Phantom** = DB IDs not found in sent logs; **Logical duplicate** = repeated UUID or repeated child/vaccine/dose key. These checks must be scoped correctly. A record persisted without a client success response is not “lost”; it must be treated as an uncertain submission requiring retry.

### 4.2 E1 — baseline, three repetitions

| Measured result | Run 1 | Run 2 | Run 3 |
|---|---:|---:|---:|
| Duration (s) | 599.836 | 600.031 | 599.997 |
| Vaccinations acknowledged | 18,330 | 18,330 | 18,330 |
| Sensors acknowledged | 1,590 | 1,590 | 1,590 |
| Vaccine ACK rate (/s) | 30.558 | 30.548 | 30.550 |
| Vaccine HTTP batch ACK p50 (ms) | 183.792 | 314.104 | 172.142 |
| Vaccine HTTP batch ACK p95 (ms) | 467.482 | **1,842.850** | 448.376 |
| Vaccine HTTP batch ACK p99 (ms) | 1,293.436 | 2,939.761 | 1,008.682 |
| HTTP and transport errors | 0 | 0 | 0 |
| Run-scoped reconciliation | PASS | PASS | PASS |

**Measured conclusion:** all prescribed client request counts and rates were achieved, with no client-observed transport/HTTP failures. The mean of the three ACK rates is **30.552/s (Calculated)**. The 500-ms vaccine ACK p95 target was met in **two of three** runs, not all three. Run 2 ended with 13,379 queued vaccination messages; run 3 ended with 6,035 total outstanding messages. Later worker recovery/drain accounted for all scoped acknowledged records, but queue backlog means ACK-rate compliance cannot be equated with sustained database processing or 60-second dashboard freshness. See `docs/milestone-4/E1_BASELINE_RESULTS.md` for detailed CPU, memory and queue samples.

### 4.3 E2 — campaign and step stress

| Test | Planned vs actual duration | Measured ACKs | Measured ACK/s | ACK p95 (ms) | Outcome |
|---|---|---:|---:|---:|---|
| Campaign | 1,800 vs **701.528 s** | 22,460 | 32.016 | 929.762 | Queue depth safety stop |
| Step 2× | 300 vs **23.669 s** | 1,670 | 70.557 | 2,085.197 | Client task backlog stop |
| Step 3× | 300 vs **138.718 s** | 16,890 | 121.757 | 514.770 | Queue depth safety stop |

The E2 client reported no HTTP 4xx/5xx or transport errors in the displayed summaries, yet the workload did not run for the prescribed full durations. **Observed safety-guard stops do not prove the precise hardware saturation point**. The maximum **121.757/s** rate was a *partial-duration quorum publisher ACK observation*; it cannot be labelled sustainable SQL inserts/s. These are valid overload observations but incomplete protocol compliance.

### 4.4 E3 — 200 concurrent dashboard users

**Measured:** 5,183 requests over 614.975 s; 705 succeeded and 4,478 failed. Success was **13.602%**. The client timeout was 15 s. Among successful responses, national-summary query p95 was **13,213.876 ms** and facility-query p95 **13,638.382 ms**, substantially exceeding the 2,000-ms target. Failed/timed-out requests were excluded from successful-query latency percentiles. The attempted E1 ingestion overlap did not yield a complete simultaneous write dataset, so the effect on vaccine write latency cannot be reliably quantified here.

**Interpretation:** the read service could not handle the scaled concurrency reliably. Indexing individual facility queries is valuable but is not, by itself, a solution to 200 users or the 20,500-user national read surge.

### 4.5 E4 — three faults and reconciliation

**F1: database-node failure.** One CockroachDB member was hard-stopped then restarted. A complete baseline-rate load acknowledged **18,330 vaccinations and 1,590 sensor readings**; all these were later present in scoped database checks with zero reported acknowledged loss. However, vaccination/sensor consumers required **manual** recovery and full-service RTO was not reliably established.

**F2: broker-node failure.** A RabbitMQ member was hard-stopped and restarted. Load ended early on an overload guard. Of **11,300 vaccine submissions**, **11,240 were ACKed**, and of **981 sensor submissions**, **979 were ACKed**. All 12,281 attempted submissions were subsequently accounted for in stored records/receipts, including some not client-ACKed. This validates scoped durability but not full-duration throughput.

**F6: ingestion API restart during burst.** The API restarted with health responding approximately **12 seconds after kill initiation**. Across baseline and burst periods, **18,516 vaccine and 1,608 sensor ACKs** were matched to stored records. **730 vaccine** and **62 sensor** submissions had no client ACK and were absent from DB; these are uncertain/failed transmissions, **not acknowledged losses**. Backlog drained later. Three distinct faults were executed including the required F1; recovery timing and automatic restoration were incomplete.

### 4.6 E5 planned maintenance, E6 idempotency and Annex C D1

**E5 measured:** during a 600-second baseline-rate load, RabbitMQ node rmq2 was gracefully stopped and restarted. All **18,330 vaccine** and **1,590 sensor** records received publisher acknowledgements; no HTTP errors/transport failures were reported. Final scoped reconciliation found all ACKed records and no logical duplicate canonical doses. Significant backlog was still present more than 15 minutes after load end and drained fully later, demonstrating ACK continuity but imperfect freshness.

**E6 measured:** the test generated 3,232 submission events across 309 ACKed requests and 1,701 unique record UUIDs. After drain, **1,701 receipts** were recorded, comprising **1,601 accepted** and **100 duplicate**; there were **1,601 canonical vaccinations**, one payload-conflict audit row and all **12 checks** passed. The test included 3% batch replay, a 500-record replayed batch and 100 pairs of competing **inserts**. **Limitation:** competing inserts are not equivalent to the prescribed two concurrent **edits** of 100 children, and there was no fully implemented edit-resolution final-state demonstration.

**Annex C D1 measured:** 20 synthetic single-record batches received publisher confirmation; after each ACK, the RabbitMQ **ingress** node rmq1 was hard-killed (SIGKILL) and restored. **20/20** trials passed SQL receipt verification; 20 ACK IDs matched 20 accepted receipts, with zero acknowledged loss, zero scoped phantom records and zero logical duplicate canonical doses. The program's ACK-to-kill **command initiation** interval ranged **0.661–1.161 ms** (median **0.960 ms**), not physical termination time. This did not demonstrate that rmq1 was the leader for each selected quorum partition or that historical global Phantom=0.

### 4.7 Applied optimisation and repeated query benchmark

**Measured configuration:** the live `vaccinations_facility_district_idx` secondary index covers `(facility_id, district_id)`. `SHOW INDEXES` confirmed its existence; a representative `EXPLAIN SELECT count(*) ... WHERE facility_id='F0001' AND district_id='D001'` selected this index with a restricted span. This is a plan selection, not by itself a latency measurement.

**Measured locally; student-provided output:** a read-only Python/psycopg benchmark alternated two access paths over **12 repetitions each**, with identical parameter values: the forced secondary index and a forced primary-index scan on the **same current database**.

| SQL access path | Samples | Median latency | Script-reported p95 |
|---|---:|---:|---:|
| Secondary index | 12 | **44.255 ms** | 455.762 ms |
| Forced primary index scan | 12 | **3,037.934 ms** | 4,673.715 ms |

**Calculated:** median latency ratio **68.65×**, corresponding to a **98.54% reduction**. The small-sample p95 algorithm selected the maximum of 12 observations, so tail percentiles should be treated as descriptive, not population estimates. This is **not** a true historical before-index-versus-after-index benchmark and **not** an E3/dashboard throughput result. The raw 24 samples are retained locally at `evidence/raw/m4-optimisation-verification/benchmark.json`; they were not uploaded or independently inspected by the GitHub documentation connection. Earlier claimed values 432.576/7.270 ms lacked located raw evidence and are superseded in this report by the new documented comparison.

### 4.8 Capacity scaling model and limitations

**Given** national peak 815 vaccinations/s. **Measured** E1 mean full-pipeline publisher ACK rate 30.552/s under the *imposed k=20 input rate*, not an isolated per-node maximum. **Assumed** headroom = 30%, linear scaling of equivalent complete pipelines and no coordination overhead.

```text
Effective illustrative ACK rate / equivalent unit
= 30.552 × (1 − 0.30) = 21.3864 records/s

Equivalent ACK-capacity units
= ceil(815 / 21.3864) = 39
```

**Calculated, illustrative only: 39 equivalent full-pipeline-capacity units.** This is **not** a verified count of RabbitMQ/CockroachDB/worker machines. E1's database backlog means even this aggregate ACK-based extrapolation is not a durable end-to-end throughput proof. Actual node sizing requires isolated sustained SQL commits/s, broker-leader and queue constraints, worker utilisation, read-side load benchmarks, independent failure domains and coordination overhead. E3 does not provide a credible basis for a national read-node count. A 30% headroom factor is a scenario assumption, not a measured optimum.

## Chapter 5 — Discussion, Limitations and Recommendations

### 5.1 Interpretation against the original pilot failures

The project provides a defensible **run-scoped durability result**: E1, E4/E5 and D1 found no missing ACKed records after drain within their test scopes. RabbitMQ publisher confirms and CockroachDB transactions/uniqueness constraints provided clear correctness boundaries, and the separate sensor queue avoided an explicitly shared vaccination/sensor backlog in the local implementation. However, ACK correctness did not imply fast processing: queue depth rose even while API requests succeeded, showing the need to measure end-to-end commit and visibility.

The network-split/clock and edit-conflict prevention mechanisms are partially addressed in the design but are not all comprehensively verified. The system recovered from injected node faults, but worker reattachment occasionally required manual action. E3 confirms that separating access through an API is insufficient when the underlying read workload still contends for database capacity. The narrow indexed SQL count improvement should not be marketed as a successful national dashboard optimisation.

### 5.2 Explicit shortcomings

1. E2 campaign and step-stress runs were **safety-limited and shorter than specified**, so precise sustained saturation and full campaign compliance remain unknown.
2. E3 completed the 200-user read scenario but the simultaneous ingestion observation was incomplete; the read p95 and success targets failed.
3. E4 F1 consumer recovery was manual, and a fully measured single-fault end-to-end RTO≤30 min was not established. Site/region recovery was never physically tested.
4. E6 preserved logical uniqueness under competing insert submissions, but **not** the prescribed 100 pairs of true concurrent edits and their resolved final states.
5. D1 killed a broker ingress node, not a verified routed quorum **leader** in every trial. Historical global phantom-free operation is not proven by a range-scoped test.
6. Replicated nodes ran on one MacBook; common disk/power/network failure was not tested.
7. Security used synthetic/mock controls and an insecure local database mode; production transport/storage encryption and legal hosting approval remain unverified.
8. The direct SQL benchmark does not estimate 200-user dashboard improvement. The 39-unit extrapolation is an illustrative *ACK* planning proxy, not production hardware sizing.
9. The published project documents do not independently prove completion of a Moodle upload, the supervised examiner-selected fault, the 12-minute presentation or the panel defence.

### 5.3 Engineering improvements prioritised

**First**, instrument SQL commit rate, broker lag, end-to-end record visibility and consumer attachment; add automatic worker reconnect/restart with bounded backoff and supervised recovery evidence. **Second**, isolate expensive dashboard reads from the write-critical database using pre-aggregated totals, controlled cache invalidation and independent read capacity; benchmark the actual concurrent API path before making latency claims. **Third**, implement a versioned edit endpoint (optimistic compare-and-swap/transactional conflict policy) and audit 100 concurrent update pairs. **Fourth**, move broker and database replicas to separate fault domains, enable appropriate TLS and at-rest encryption, validate backups/journal catch-up and disaster-recovery restore, and secure licensing/cost estimates before production use.

These recommendations describe future work; no additional tests are asserted to have occurred.

## Chapter 6 — Conclusion

The NIDH project produced a working local, synthetic-data distributed pipeline, justified technology selection, replicated quorum messaging and SQL storage, auditable UUID receipts, read controls, and a sequence of scored workloads and fault experiments. **Measured** baseline publisher acknowledgement throughput was stable near **30.55 vaccinations/s** at k=20, and **20/20** ingress-node durability trials recovered acknowledged records. Duplicate and replay experiments preserved the canonical logical-dose invariant within their tested scope. The system nevertheless exhibited high queue lag, inconsistent acknowledgement tail latency, safety-limited burst tests and very poor concurrent dashboard responsiveness. The recorded SQL secondary-index benefit is substantial for a specific count query but not proof of national dashboard capacity.

The principal distributed-systems lesson is that **quorum confirmation, database persistence, service availability, query performance and physical disaster tolerance are separate properties requiring separate evidence**. The design and measurements support further engineering but do not justify declaring the local implementation production-ready.

> **Student authorship action:** Part C5 requires the student's analysis, conclusions and recommendations to be their **own**. This conclusion is an AI-assisted proposal; the student must critically rewrite/endorse the interpretation after checking the actual records and be prepared to explain all procedures without AI assistance.

## References (IEEE style)

[1] Uganda Christian University, “DSC3219 Cloud and Distributed Systems: Advent 2026 Semester Examination,” Parts A–C and Annexes A–C, project examination paper, 2026.

[2] RabbitMQ, “Quorum Queues,” *RabbitMQ Documentation*. [Online]. Available: https://www.rabbitmq.com/docs/quorum-queues. Accessed: Nov. 23, 2026.

[3] RabbitMQ, “Publishers,” *RabbitMQ Documentation*. [Online]. Available: https://www.rabbitmq.com/docs/publishers. Accessed: Nov. 23, 2026.

[4] Cockroach Labs, “Developer Basics,” *CockroachDB Documentation*. [Online]. Available: https://www.cockroachlabs.com/docs/stable/developer-basics.html. Accessed: Nov. 23, 2026.

[5] D. Ongaro and J. Ousterhout, “In Search of an Understandable Consensus Algorithm,” in *Proc. 2014 USENIX Annual Technical Conference*, 2014, pp. 305–319. [Online]. Available: https://www.usenix.org/conference/atc14/technical-sessions/presentation/ongaro.

[6] Republic of Uganda, “Data Protection and Privacy Act, 2019,” *Laws of Uganda*, Uganda Law Reform Commission. [Online]. Available: https://publications.ulrc.go.ug/laws-of-uganda/19/acts/218. Accessed: Nov. 23, 2026.

**Reference-check note:** Official documentation links and bibliographic metadata were drawn from the existing repository reference register. Verify the exact applicable product edition/version and citation metadata before formal submission; vendor statements are not direct evidence of the local benchmarks.

## Appendix A — Evidence map and reproducibility

| Experiment or claim | Tracked documentation | Raw evidence (student's local Mac; not GitHub-committed) |
|---|---|---|
| E1 baseline | `docs/milestone-4/E1_BASELINE_RESULTS.md` | `evidence/raw/m4-e1-r1-5e18cf18cbd1/`, `m4-e1-r2-a788d878ecd1/`, `m4-e1-r3-4ebea341d8a0/` |
| E2 burst/step | `docs/milestone-4/M4_EXECUTION_RESULTS_AND_SCALING.md` | `m4-e2-campaign-b0b4aefa0806/`, `m4-e2-stress2-1b7f4980dea0/`, `m4-e2-stress3-c899eb5a790a/` |
| E3 readers | `docs/milestone-4/E3_CONCURRENT_READ_PROTOCOL.md` | `m4-e3-2b15bf8bf5a7/` |
| E4 faults | M4 consolidated results §5 | `m4-e4-f1/`, `m4-e4-f2/`, `m4-e4-f6/` |
| E5 rolling restart | M4 consolidated results §6 | `m4-e5-rolling-restart/` |
| E6 idempotency | `prototype/generator/e6_test.py` | `m4-e6/` |
| D1 durability | `prototype/generator/d1_durability.py` | `m4-annex-c-d1/` |
| Query index | `prototype/db/m4_facility_district_index.sql`; `docs/milestone-4/OPTIMISATION_INDEX_VERIFICATION.md` | `m4-optimisation-verification/benchmark.json` |

Unless otherwise indicated, evidence paths in the last column are relative to `evidence/raw/`. All run-scoped claims require preserving the actual sent/ACK records and exact commands/queries, not only a summary. The original `m3-prototype` tag should remain unchanged. **Do not upload passwords, access tokens, local .env files, generated health-like identifiers or Docker volumes into a public repository.**

**Submission protocol:** verify required Moodle filenames, add any permitted evidence archive securely, check this report against raw runs, render the official required format, and retain a proof of portal submission. After the panel, Annex B requires **deletion of generated datasets, database volumes, containers and cloud resources within seven days** and a signed deletion declaration.

## Appendix B — Contribution declaration (student review required)

This is an **individual project**. The repository's `CONTRIBUTIONS.md` and Milestone 3 contribution log describe the authorship tracking. The student must enter their final author identity, list their own concrete design/implementation/testing actions with commit or evidence references, and personally confirm that no prohibited code sharing occurred. GitHub commits and assistant-generated prose alone are not a signed human contribution declaration.

**Proposed student declaration to verify and personalise:** “I designed, implemented, executed and reviewed the work documented here to the extent supported by my repository commits, demonstrations and recorded experiments. I have checked the reported evidence and can explain the technical decisions, code and limitations. Any third-party material is disclosed in THIRD_PARTY.md.” Do **not** sign until this wording accurately reflects work performed.

## Appendix C — AI-use declaration (student review required)

**Tool:** OpenAI ChatGPT (GPT-6).  
**Purposes:** examination-requirement interpretation, conceptual architecture and technology comparison, code drafting/debugging for selected prototype and workload scripts, command guidance, evidence summarisation, capacity arithmetic, query optimisation interpretation, Markdown/Word report drafting and presentation planning.  
**Student involvement:** executed and supplied local terminal observations; must independently review every script, query, benchmark and claim; accepts responsibility for verifying, understanding and amending the final submission.  
**Limitations:** AI-generated text is not cited as evidence; authority derives from the examination paper, official technology documentation and preserved raw experiments. No AI assistant may be used in supervised testing or panel questioning under [1].  
**Status:** **Draft declaration**; the student must review, complete and submit as required for each affected milestone.

## Appendix D — Oral defence overview (not a substitute for the student's presentation)

A 12-minute presentation can be structured as: 1 minute problem/targets; 2 minutes architecture and ACK point; 2 minutes distributed storage/duplicates/roles; 3 minutes E1–E3 results and saturation; 2 minutes E4–D1 reliability/reconciliation; 1 minute indexed-query optimisation/scaling limitations; 1 minute lessons and conclusions. For the roughly six-minute questioning period, prepare to explain the difference between RabbitMQ ACK and database commit, why an RPO=0 claim is scoped to acknowledged IDs and faults, what the E3 failures mean, why E6 lacks real edits, and why a local three-node cluster is not three physical failure domains.
