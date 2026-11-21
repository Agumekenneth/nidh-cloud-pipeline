# ADR-002 — Replication, acknowledgement, and failure handling (PROPOSED)

**Status:** Proposed for student technical review; not approved, built, tested, or submitted.  
**Exam basis:** UCU DSC3219 Part A durability/failure requirements; Part B M1/M3; Annex A A1/A2; Annex C.

## Examination obligations

- At least **3 logical queue/stream partitions** for parallelism and **2 independently stoppable, replicated** broker nodes (or qualifying managed multi-zone queue). Partitions alone do not establish broker fault tolerance.
- At least **3 database nodes**, documented partitioning strategy, replication and consistency settings (or a qualifying managed service).
- Single node/zone failure: **RPO = 0 for acknowledged records**, RTO within 30 minutes. Region-level RPO <=5 minutes and RTO <=4 hours are **design-only** targets.
- Exact ingestion API ACK stage declared in M1 and M3; Annex C demands at least **20** ACK-then-kill durability trials and exact sent/ACK/DB reconciliation.

## Proposed two-layer replication

### Layer 1: ingress durability and queue parallelism

Candidate broker: **Apache Kafka or Redpanda**. Compare these (and potentially a RabbitMQ equivalent) in M2 before committing.

Proposed vaccination topic: **3 logical partitions; replication factor 3 across 3 independently stoppable brokers**, with `min.insync.replicas=2`, producer `acks=all`, producer idempotence enabled, committed log retention long enough for recovery and replay. Sensor messages flow through **an isolated topic with its own partitions, quotas/consumer resources**; shared hardware alone does not guarantee performance isolation.

Note the exact Kafka nuance: `acks=all` waits for the current in-sync replica set; `min.insync.replicas=2` sets the minimum required ISR, **not a universal promise that all three copies are always acknowledged**. When ISR drops below 2, fail the publish instead of returning an ingestion success ACK. Broker replication does **not** imply exactly-once database writes.

**API batch semantics:** Do not return a blanket successful 500-record batch ACK until the broker has confirmed durable handling of **every record in that success response**. On partial or uncertain outcomes return a retryable response and keep stable client-generated UUIDv4 `record_id` values. Client retries may produce duplicate events, so DB writes must be idempotent. The detailed batch-atomicity/reconciliation design is an OPEN decision.

Consumer offsets may advance **only after safe database commit or durable rejection handling**. Restarting after a kill may redeliver messages; duplication at the stream boundary is expected and handled by DB uniqueness/transaction rules.

### Layer 2: operational database state

Candidate database: **CockroachDB**, 3 nodes, **three replicas per eligible data range** (confirm actual zone configs and settings), Raft majority (2 of 3), SQL serializable transactions. **Do not** equate 3 DB containers with a demonstrated three-way data-replica configuration without checking range placement.

Proposed logical constraints:
- `record_id`: unique UUIDv4 primary key / idempotence identifier.
- `child_id`, `vaccine_code`, `dose_no`: required logical-duplicate checks in Annex C; prevent two logical vaccinations for the same dose while preserving conflicting input and conflict audit evidence.
- Conditional update / version check for >=100 concurrent edits, with deterministic resolution policy specified *before* testing.
- Avoid `district_id` as the sole shard/partitioning key because the test has a 20%-traffic hotspot district. Assess high-cardinality UUID-based distribution and logical-dose uniqueness indexes with representative skew.
- District summaries served through pre-aggregated/cache read path; read roles and audit trail mandatory.

A DB Raft write protects committed state while the messaging layer protects unprocessed, acknowledged events. **The two durability boundaries are different**: API ACK may occur after replicated broker commit and before database materialisation, provided the broker's committed data is recoverable. Annex C compares DB state **after the queue drains**.

## Failure behavior (expected, not observed)

| Scenario | Required predicted behavior | Evidence |
|---|---|---|
| One broker hard-stopped (F2) | Remaining two can retain leader/quorum and accept eligible replicated writes under correct ISR settings; failures/retries are logged | Stop broker; test producer ACK success/failed requests, leadership, lag and recovery |
| One DB node hard-stopped (F1) | Remaining two may maintain majority for eligible ranges; retries/latency possible; no ACK loss after drain | Stop DB node; capture reconfiguration and exact reconciliation |
| DB partition (F5) | Majority side may progress; minority must not independently accept unsafe commits | Isolate 1 DB node; demonstrate majority/minority behavior and recovery |
| Processor killed mid-batch (F3) | Safe redelivery, replay/unique-key protection; zero logical duplicates | Kill processor, restart, drain and compare IDs |
| Whole MacBook host fails | **ALL 3 containers for each cluster may fail together.** No single-host high availability or regional RPO=0 claim is justified | Production solution separately places replicas in different AZs; prototype does not prove it |

## Deployment boundaries

**Exam prototype (revised ADR-003):** local MacBook with Docker Compose and independently stoppable broker/DB containers. It demonstrates logical node failure, **not** independent physical hosts/zones. The technologies, version and resource footprint remain subject to Milestone 2 comparison and empirical local feasibility.

**Production proposal:** distinct AZs/hosts for quorum members; explicit regional backup/DR plan with RPO<=5m / RTO<=4h; separately reasoned calculated availability and USD 8,000/month gross cost. Zone failure and full-region outage are not demonstrated by the one-VM prototype.

## Tests and approval gates

- [ ] Compare Kafka vs Redpanda (plus credible broker alternative) on licensing, operations, resource usage, fault behavior, cost; choose and pin version.
- [ ] Compare CockroachDB with at least one credible distributed DB alternative; verify license/grace period, memory needs, range replication, SQL consistency and split-brain behavior.
- [ ] Verify 3 partitions and 3 broker nodes with effective replication and individual stop tests.
- [ ] Verify 3 DB nodes and actual replicated ranges/consensus; do not rely only on process count.
- [ ] Run request-level ACK-after-durable-commit test and negative case with insufficient ISR.
- [ ] Verify consumer offset commit after DB write and crash reprocessing.
- [ ] Perform Annex C reconciliation (Lost, Phantom, two duplicate definitions) and **>=20 ACK-then-hard-kill D1 trials**.
- [ ] Record actual CPU, RAM, latency, queue lag, availability/error rates and downtime; label each numeric value Measured/Calculated/Assumed.
- [ ] Write and verify exact IEEE references and AI-use declaration.

## Verified documentation for follow-up assessment

- Apache Kafka, “Design,” https://kafka.apache.org/43/design/design/
- Apache Kafka, “Topic Configs,” https://kafka.apache.org/44/configuration/topic-configs/
- Redpanda, “Manage Topics,” https://docs.redpanda.com/streaming/current/develop/manage-topics/config-topics/
- Cockroach Labs, “Distributed DB,” https://www.cockroachlabs.com/glossary/distributed-db/
- CockroachDB research paper, https://www.cockroachlabs.com/pdf/cockroachdb-the-resilient-geo-distributed-sql-database-sigmod-2020.pdf

**AI assistance:** ChatGPT proposed and drafted this ADR and supporting diagram. Student must verify, amend, understand, and log this assistance in milestone declarations. Architectural conclusions submitted for marking must be the student's own.
