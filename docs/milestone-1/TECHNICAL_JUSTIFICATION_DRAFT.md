# M1 — Architecture and resilience technical justification (≤4-page candidate)

**Status:** Analytical draft for student evaluation; verify the specific broker/database semantics before final submission. **Scope:** full national production design, with a *separate local Docker examination prototype*. Numerical values are labelled **Given**, **Calculated** or **Assumed**. The editable architecture and failure diagrams, five-failure table, and calculations are separately filed and not counted as written-justification pages under the exam [1].

## 1. System boundaries, acknowledgement and event delivery

The NIDH has three distinct input paths: offline-capable clinic tablets uploading batches of up to 500 vaccinations, synthetic SMS/USSD submissions from small clinics, and temperature sensors. The clients preserve **client-generated UUIDv4** vaccination identifiers across retries. The ingestion tier authenticates and validates the envelope, enforces request/size limits, and publishes into **separate durable vaccination and sensor streams**. The separation protects critical vaccination writes from the much higher count of sensor messages. Service-level separation requires **independent consumer capacity, bounded workers or quotas**, not merely two queue names.

**Selected design contract, not yet implemented:** A batch receives an API success response *only when every record counted as accepted has received the configured broker's durable replicated publisher confirmation* [3]. An uncertain confirmation produces a retryable response and reuse of the same IDs. A partial broker write can occur even when the API returns a non-success; therefore **at-least-once delivery plus idempotent database processing** is necessary. Broker confirmation is a storage durability boundary, **not a database-transaction acknowledgement**. Consumer offsets/acknowledgements advance only after permanent database outcome recording. Annex C then checks the authoritative data after the stream drains [1]. The case of different UUIDs for one logical dose must be explicitly handled rather than converted to two vaccination rows.

## 2. Replication, failure domains and fault tolerance

The **production design** places redundant ingress/API instances and brokers and database members across **three independent Availability Zones**. A load balancer checks API health and routes around unhealthy instances. Each stream must have **at least three logical partitions and replicated data copies across independently stoppable broker members**, to demonstrate both parallelism and fault tolerance. The three database members must similarly have **verified data-shard/range replication**, not just three containers.

**Proposed application-level datastore contract (subject to M2 validation):** use three copies per shard, a documented majority write acknowledgement, and authoritative/quorum reads for correctness-critical decisions. A CouchDB-like `n=3, w=2, r=2` design gives quorum overlap (`r+w>n`) but **does not guarantee serializable multi-document transactions**. Use a canonical document key for each `(child_id,vaccine_code,dose_no)` and conditional revision updates; if submission receipts are separate documents, replay and reconciliation must repair a crash between the canonical dose write and its receipt. Public aggregates can use eventual reads only while freshness remains inside the 60-second target. Confirm exact semantics using the selected datastore's official documentation in M2.

A three-voter consensus group can usually continue with **two** available voters after one failure. Under a partition, the minority cannot safely commit independent writes while the majority has authority. Raft's leader-election and log-safety principles explain the majority reasoning [2], but this is an **illustration**, not a claim that every candidate database (including CouchDB) implements Raft. In M2, compare the actual leader/quorum or revision-consistency rules of the chosen store, and specify the transaction scope, replica placement and data partition key [5].

**Local examination prototype:** three broker containers and three database containers can be independently stopped on one MacBook, but all share the same physical host/disk/power. A host loss is therefore a common-mode failure. We must not use local Docker results to claim real Availability Zone failover. Multi-zone placement and disaster recovery are *design-only* results in M1.

## 3. Fault detection, recovery and planned downtime

To address the five earlier pilot failures, monitor disk utilisation, failed health probes, member heartbeats, quorum/leader changes, queue lag, API p95/p99 latency, producer-confirmation failure, slow-query and memory/CPU pressure. **A slow node is not automatically a dead node:** apply operation timeouts, bounded retries and circuit-breaking while retaining fault evidence.

For **disk exhaustion or node crash**, stop routing to unhealthy members, maintain a legal quorum, alert on low capacity, replace/rejoin the node and restore a verified replica. For **planned maintenance**, preflight replica health and perform one-at-a-time rolling restart with catch-up between members; a multi-node simultaneous restart would defeat quorum. The required **single-fault RPO=0** applies only to acknowledged records. The **RTO≤30 minutes** includes restoration of service and any backlog/aggregate catch-up, not merely the time until a container launches.

For **network partitions**, avoid split brain by refusing unsafe minority writes; after reconnection, restore the replication state and reconcile records. Device clock drift is handled by recording both the original device timestamp and a trusted server timestamp, flagging implausible offsets, and using deterministic version/concurrency decisions rather than silently trusting the client clock.

## 4. Overload, duplicates and hotspot prevention

The **Given** campaign creates approximately **1.1 million vaccination records within 30 minutes** (about 611/s on average) with an 815/s plateau. A durable queue absorbs transient rate mismatches before the database. Back-pressure must bound pending work; rate-limiting and 429/Retry-After prevent overload from becoming an uncontrolled retry storm. Offline clients use exponential backoff with jitter and **unchanged UUIDs**, while worker concurrency is limited according to measured DB capacity. Noncritical sensor work has reserved or separately bounded capacity so it does not starve vaccination processing.

Duplicate control has **two keys**: a unique submission UUID (`record_id`) and the **logical dose** (`child_id, vaccine_code, dose_no`). A repeated UUID is an idempotent replay; a different UUID with the same logical dose is handled as a semantic conflict, **not** a second vaccination. Store auditable per-UUID receipt/outcome information so that acknowledged submissions remain traceable even when a conflicting dose is not materialised. Optimistic version checks or serializable transactions prevent concurrent edits silently overwriting. The exact schema/transaction mechanism is **dependent on the M2 database choice** and must pass E6's 100 concurrent edits.

To reduce the **20%-traffic hot-district** risk, avoid using district ID alone as the physical partition key. Hash or distribute by a high-cardinality stable ID while preserving secondary access paths to district aggregates; investigate index hotspots and read locality. In CAP/PACELC terms, consistency-oriented quorum writes may reject requests during a minority partition and incur extra cross-zone latency even when the network is healthy. This is an explicit trade-off for protecting acknowledged vaccination integrity [2], [5].

## 5. Read isolation, visibility and privacy

The system should not run public summaries directly against the hot vaccination-write path. Incremental district/national materialised totals, cache expiry/refresh and a separate analytical read path support **Given** query p95 ≤2 s and new-record visibility ≤60 s. Public users receive aggregates only. The read API enforces at least two distinct roles (district-restricted and national analyst) with read audits; page or limit expensive facility queries. The **20,000 public + 500 analyst** surge is an architectural capacity consideration, not the 200-user scaled E3 profile. Races between writer and aggregate updater need a measurable freshness watermark.

Use **only wholly synthetic identities and mock SMS**, TLS on client/API and inter-service links where feasible, least-privilege credentials, audit records and an explicit at-rest encryption plan. Uganda's Data Protection and Privacy Act, 2019 is the governing legal context stated by the exam [1], [6]; location and retention of an actual production deployment need a separate legal/hosting assessment. The local prototype is not a production health-data system.

## 6. Availability, disaster recovery and verification boundaries

**Given** ingestion availability target 99.95% corresponds to **Calculated** 262.8 minutes of permissible downtime per 365-day year, and the 99.9% read-API target to **525.6 minutes**. The [availability worksheet](AVAILABILITY_AND_DR_WORKSHEET.md) gives an explicit illustrative quorum/series model with every component reliability marked **Assumed**. It is *not* proof of real annual uptime; correlated zone/network/storage failures limit the independence assumption.

**Given** one node/zone: acknowledged-record RPO=0 and full-service RTO≤30 min. **Given** full-region outage: design-only RPO≤5 min and RTO≤4 h. A secondary region needs continuously copied committed journal events with lag monitored below five minutes, recoverable backups, documented restoration sequence, pre-provisioned security/network routes and a realistic replay/catch-up budget; backups at an unspecified interval are insufficient to support a five-minute RPO. These measures must be justified with the selected technology and a dated, gross production-cost model in M2.

**Evidence plan:** E1–E6 measure actual p50/p95/p99, lag, resource usage, restart behavior, 200 readers, 3 fault injections including F1 or F5, 3% retries, 100 edits and a 500-row batch replay. Annex C additionally requires **20 ACK-then-SIGKILL tests**, append-only sent/ACK logs, and no acknowledged loss, phantoms or logical vaccination duplicates **after draining**. The local prototype's 2 physical cores and 7.66 GiB Docker RAM allocation are reported limitations, not reasons to remove mandatory cluster-node counts.

## Primary sources for IEEE formatting

[1] Uganda Christian University, “DSC3219 Cloud and Distributed Systems: Advent 2026 Examination,” Parts A–C, Annexes A–C, 2026 (course handout).

[2] D. Ongaro and J. Ousterhout, “In Search of an Understandable Consensus Algorithm,” *2014 USENIX Annual Technical Conference*, 2014. https://www.usenix.org/conference/atc14/technical-sessions/presentation/ongaro

[3] RabbitMQ, “Streams and Superstreams (Partitioned Streams).” https://www.rabbitmq.com/docs/streams (broker candidate; verify selected release).

[4] Amazon Web Services, “Regions and Zones,” *Amazon EC2 User Guide*. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-regions-availability-zones.html (production-zone reference only).

[5] Apache CouchDB, “Shard Management,” *Apache CouchDB 3.5 Documentation*. https://docs.couchdb.org/en/stable/cluster/sharding.html (candidate reference; implementation not selected).

[6] Uganda Law Reform Commission, “Data Protection and Privacy Act, 2019,” *Laws of Uganda*. https://publications.ulrc.go.ug/laws-of-uganda/19/acts/218

**Before submission:** student checks conclusions, exact source claims and order of IEEE citations; use Trebuchet MS 12, 1.5 spacing and justified alignment for the final M5 report, and compress this justification to ≤4 pages when rendered for M1. The diagrams/table/calculation appendices are separate. No evaluation or resilience target is reported here as achieved.
