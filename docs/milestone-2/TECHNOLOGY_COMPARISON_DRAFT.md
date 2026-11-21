# Milestone 2 — Technology shortlisting and defensible selection (WORKING DRAFT)

> **SUPERSEDED SHORTLIST (22 Nov 2026):** The earlier RabbitMQ Super Streams and CouchDB recommendations below are retained solely for comparison history. Tested preferred candidates are **RabbitMQ 4.3.8 three partitioned quorum queues with x-modulus-hash routing** and **CockroachDB v26.2.12 three-node distributed SQL**. See the newer evidence files in `docs/milestone-2/`. This is not the final <=6-page selection report; pricing, citations, privacy and updated named architecture still need sign-off.

> **Status: evidence-based shortlist, NOT an approved final stack or submitted M2 report.** All performance and resource-suitability claims are unverified locally until the actual multi-node test. The exam and Annexes A–C remain authoritative. Final M2 report has a **6-page limit**, **4–6 justified comparisons including the datastore**, traceability, gross <=USD 8,000/month infrastructure cost and privacy analysis.

## Reconfirmed development constraints

- **Student-measured:** 2 physical CPU cores, 4 logical CPUs, 16 GB host RAM; Docker Linux VM: 4 vCPUs and 8,221,085,696 bytes (~7.66 GiB) allocated.
- **Student-reported:** 163.48 GB storage (still needs `df -h /` to distinguish available from total).
- **Annex A default**: >=4 CPU cores, 16 GB RAM, >=40 GB disk; smaller machines may use approved lighter alternatives and a permitted divisor `k` in {20,10,5,2,1}. `k=20` is the **proposed initial** setting, **not** a waiver of node counts.
- **Fixed requirements:** >=3 logical messaging partitions and >=2 independently stoppable replicated broker members; >=3 replicated distributed DB nodes with partitioning/consistency; durable ACK, exact reconciliation and 20 D1 acknowledged durability kill trials; E3 still has 200 virtual readers.
- **Deployment:** local MacBook + Docker Compose per ADR-003; the production multi-AZ architecture is a separate M1 design and is **not demonstrated by local containers**.

## Comparison 1 — Message-broker alternatives

| Candidate | Supports >=3 logical partitions and replicas? | Relevant strength | Concern for this exam | Status |
|---|---|---|---|---|
| **RabbitMQ Streams + Super Streams** | **Yes, if configured:** a super stream consists of 3+ partition streams; each underlying stream must have an effective 3-member replica set, with quorum publisher confirms [R1] | One broker family handles partitioned streams, persistent replay, quorum replication and named consumers; stream-specific memory diagnostics [R1][R2] | More setup complexity than ordinary queues. Verify partition membership, persistent stream data, correct client library, and failover. Disk I/O/page cache need measurement | **First pilot candidate** |
| **Apache Kafka, 3 brokers (KRaft)** | Yes: 3+ topic partitions, replication factor 3, producer `acks=all`, min in-sync replicas 2 [R3] | Strong standard partition and broker semantics; broad ecosystem | JVM services + KRaft metadata/controllers; tuning on 7.66 GiB and 2 physical cores may constrain burst/fault tests | Comparator |
| **Redpanda, 3 brokers** | Yes: Kafka-compatible replicated partitions [R4] | Simplifies some Kafka operations and offers developer mode | Official production recommendation >=2 GB memory **per core, per broker**, and recommends independent hosts; not a fit to *production* sizing on this laptop, though dev mode may still run [R4] | Lower priority |

**Provisional choice:** Try three RabbitMQ nodes and create **a 3-partition super stream with three stream replicas per partition**, verify via `rabbitmq-streams stream_status`. Measure real resident memory and disk I/O rather than claiming it is lightweight in advance.

**Important broker semantics:** Publisher confirms from a replicated RabbitMQ stream are returned after replication to quorum [R1]. A successful API ACK must only follow confirmed durability for **all records counted as accepted** in that batch. Retried streams and consumers may redeliver; database idempotence is a distinct responsibility. Stream-client delivery/offset commitment semantics must be validated separately.

## Comparison 2 — Distributed database alternatives

| Candidate | Built-in 3-node distributed storage? | Integrity / consistency | Constraints and trade-off | Status |
|---|---|---|---|---|
| **Apache CouchDB clustered** | **Yes:** cluster supports sharding (`q`) and replication (`n`). With `n=3`, default read/write quorum is 2 [R5] | Per-document MVCC revision checks prevent blind concurrent overwrite; hashed document IDs permit deterministic logical vaccination key [R6] | No general multi-document serializable SQL transactions/unique composite indexes; application must define a **single-document canonical dose key** plus separate idempotency/conflict audit and verify correctness against E6 | **First pilot candidate** |
| **CockroachDB, 3 nodes** | Yes: Raft-replicated SQL ranges, distributed transactions [R7] | Serializable SQL transactions and unique constraints make concurrent edits and duplicate-dose enforcement much clearer | Official vendor dev/test guidance and current multi-node licensing introduce significant sizing/operational burdens; unlicensed 3-node clusters are throttled after 7 days; academic free license requires application [R8][R9] | Strong functionality, **lower local resource priority** |
| **Apache Cassandra, 3 nodes** | Yes: partitioned ring with tunable replication/quorum [R10] | Conditional/lightweight transactions could guard duplicate dose; schema design heavily query-led | JVM heap and compaction resources, conditional-write complexity; no generic SQL ACID cross-partition support | Comparator |

**Provisional choice:** Validate CouchDB first as a lower-complexity three-node sharded/replicated document cluster. **No claim of lower observed memory use yet.** Failure to implement safe logical-dose uniqueness, controlled updates, and append-only conflict history is a **disqualifying outcome**, even if the nodes appear healthy.

**Proposed logical key invariant:** For one logical dose, derive deterministic CouchDB document ID from `(child_id, vaccine_code, dose_no)`, with a balanced hash-based partition prefix instead of `district_id`. Retain the Annex B `record_id` UUIDv4 in the document and a separately audited map of submitted UUIDs. On replay, check the known UUID and return idempotently; on a different UUID targeting the same dose, respond with a controlled 409/conflict workflow and durable audit (never silently overwrite). This is a proposed application protocol to be tested, **not** a built-in CouchDB multi-document transaction guarantee. Use single-document revision checks to guard 100 concurrent edits; preserve raw conflicting inputs for exam reconciliation.

## Comparison 3 — Ingestion API

| Candidate | Benefit | Trade-off | Shortlist |
|---|---|---|---|
| Python + FastAPI (ASGI) | Student familiarity, JSON/schema validation and async handling, simple testing | Must implement durable stream publisher ACK and idempotence correctly; validation and broker clients may block if used naively | **First choice** |
| Node.js + Express | Existing student experience, strong asynchronous I/O | Additional language split if generator/analysis is Python; same durable ACK responsibilities | Alternative |

**Prototype gate:** Measure p95 ingestion ACK <=500 ms at `k=20`; do not equate request acceptance in RAM with durable broker confirmation.

## Comparison 4 — Read API and dashboard

| Candidate | Benefit | Trade-off | Shortlist |
|---|---|---|---|
| FastAPI + simple HTML/JavaScript status page | Minimal extra services, 2 enforced read roles and audit feasible | Need explicit caching/aggregation strategy for 200 virtual users and p95<=2s | **First choice** |
| Streamlit dashboard | Quick notebook-like charts and demonstrator familiarity | Additional process/memory overhead and app-level session/read isolation complexity | Alternative |

## Comparison 5 — Measurements and deployment

| Candidate | Benefit | Trade-off | Shortlist |
|---|---|---|---|
| Docker Compose + `docker stats` + structured JSON/CSV logs + load scripts | Minimal footprint and one-command start; detailed evidence scripts can capture ACKs and reconciliation | Manual metrics instrumentation / log capture needed; no production orchestration | **First choice for exam prototype** |
| Docker Compose + Prometheus/Grafana | Better multi-service dashboards and time series | More CPU/RAM, setup burden on 2 physical cores | Add only if resource measurements permit |

**Cost/security distinction:** The exam's **<=USD 8,000/month** applies to the **proposed production infrastructure**, not the actual cost of the laptop Docker prototype. Produce a sourced, monthly **gross** production budget for 3-AZ hosting, backup/DR and network, even though the student won't deploy that infrastructure. Require wholly synthetic identifiers, enforced two read roles, read audit, secrets hygiene, transit encryption where feasible, at-rest controls and mock SMS.

## Evidence-first selection: acceptance gate

1. Run three-node RabbitMQ Super Stream **alone**. Verify actual 3+ partitions and each partition's follower replicas; hard-stop each broker in turn, verify publisher confirmation/recovery and real memory use.
2. Run three-node CouchDB **alone**. Verify `_membership`, `q` and `n=3`, quorum writes and document distribution; hard-stop one node and verify acknowledged document survives. Confirm responses under failed quorum.
3. Run *both* clusters, then minimal API/worker and `k=20` synthetic events; capture peak memory, CPU, queue lag, ingestion ACK latency and failures. **No fabricated benchmark results.**
4. Verify logical duplicate invariants, concurrent edits and conflict audits under crashes and retries. If CouchDB's document model complicates safe E6 outcomes, reconsider CockroachDB (after capacity/license review), or the permitted alternative environment.
5. After technical approval, pin all component versions and create an ADR with an explicit **Accepted** status. Until then all names in M1 diagrams remain illustrative.

## Source register — primary authorities to verify for final IEEE bibliography

- [R1] RabbitMQ, “Streams and Superstreams,” https://www.rabbitmq.com/docs/streams
- [R2] RabbitMQ, “Reasoning About Memory Use,” https://www.rabbitmq.com/docs/memory-use
- [R3] Apache Software Foundation, “Kafka Configuration — Topic Configs,” https://kafka.apache.org/44/configuration/topic-configs/
- [R4] Redpanda, “Requirements and Recommendations,” https://docs.redpanda.com/streaming/current/deploy/redpanda/manual/production/requirements/
- [R5] Apache CouchDB, “Shard Management,” https://docs.couchdb.org/en/stable/cluster/sharding.html
- [R6] Apache CouchDB, “Technical Overview,” https://docs.couchdb.org/en/stable/intro/overview.html
- [R7] Cockroach Labs, “Architecture Overview,” https://www.cockroachlabs.com/docs/stable/architecture/overview.html
- [R8] Cockroach Labs, “Licensing FAQs,” https://www.cockroachlabs.com/docs/stable/licensing-faqs
- [R9] Cockroach Labs, “Production Readiness Checklist,” https://github.com/cockroachlabs/cockroachdb-skills/blob/main/skills/cockroachdb-operations-and-lifecycle/reviewing-cluster-health/references/production-readiness.md
- [R10] Apache Cassandra, “Hardware Choices,” https://cassandra.apache.org/doc/latest/cassandra/managing/operating/hardware.html

Source identifiers **R1–R10** are working-register IDs, **not final IEEE citation numbers**. Verify exact text, version, and accessed date; number in order of appearance in the submitted report.

## Outstanding tasks

- [ ] Verify local disk **free** space with `df -h /`
- [ ] Verify 3-node RabbitMQ memory, partition and stream replication
- [ ] Verify 3-node CouchDB memory, partition and read/write quorums
- [ ] Confirm no third-party licensing restrictions for chosen versions
- [ ] Implement/test canonical logical dose ID, duplicate UUID reconciliation and conflict audit
- [ ] Freeze stack only when a repeatable demonstration satisfies Annex A and C
- [ ] Student review of M2 comparisons; rewrite and format for <=6-page submission
