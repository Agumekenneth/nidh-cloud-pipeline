# Milestone 2 — Technology decision and local feasibility validation

> **CURRENT STATUS (22 Nov 2026):** The preliminary candidate lists below are historical. Actual tested choices: RabbitMQ 4.3.8 with three hash-routed quorum queues (three voting replicas each), and CockroachDB v26.2.12 with three live nodes and verified SQL range replication. Broker publisher-confirm, single-node graceful/SIGKILL fault and UUID retention checks passed; CockroachDB sequential integrity, graceful node outage and recovery passed. CouchDB was removed locally. Final M2 report, cost model, tool-named diagram and Moodle submission remain outstanding. Do not infer M3 readiness or full E1–E6 completion.

> **Pilot update (21 November 2026):** The first practical broker test now uses **RabbitMQ 4.3.8, three independently stoppable nodes, and a planned 3-queue quorum-shard topology behind a built-in `x-modulus-hash` exchange**, rather than automatically adopting RabbitMQ Super Streams. Stronger per-confirmation quorum-queue durability is the motivation. The committed setup at [experiments/m2-rabbitmq](../../experiments/m2-rabbitmq/README.md) currently **only provisions three broker containers**; logical partitions and quorum queues remain **to be configured and verified after initial memory/cluster measurements**. Kafka/Redpanda and Super Streams remain comparators. This is not yet a final M2 stack decision.

**Status:** Proposed evaluation plan, not an implementation or an exam submission.  
**Exam basis:** DSC3219 Part B M2, Annex A and Annex C.  
**Host measured by student:** 2 physical cores / 4 logical CPUs, 16 GB physical RAM, Docker VM ≈7.66 GiB, 151 GiB available on root filesystem.  
**Deployment decision:** local Docker Compose prototype; independent three-zone *production* architecture remains a design-only M1 concept.

## Required M2 report (≤6 pages)

1. One-page stack table for gateway/ingestion, messaging, processing, operational datastore, analytics/read store, cache, coordination, orchestration, monitoring, security, CI/CD, hosting.
2. Four to six technology comparisons (the distributed operational DB is mandatory), each supported by official sources on consistency, throughput, operations, licence, skills, costs.
3. Traceability table: Part A failure/risk → design mechanism → selected technology feature → future test.
4. **Gross** production monthly cost model ≤USD 8,000, including compute, storage, network, backup, monitoring and multi-zone operation. AWS credits/local laptop costs are not an appropriate deduction.
5. Data protection: synthetic prototype only, TLS/at-rest plan, district-scoped read RBAC, audit, secrets/mock SMS and hosting justification.
6. Update the M1 architecture drawing with selected component names **after** approval.

## Technology comparison shortlist

| Decision | First pilot | Alternatives | Gate before approval |
|---|---|---|---|
| Replicated, partitioned messaging | **RabbitMQ Streams with 3-partition Super Stream**, configured with actual stream replicas on 3 broker containers | Kafka (3 brokers), Redpanda (3 brokers); compare RabbitMQ quorum queues for stricter per-confirm fsync but independently demonstrate >=3 logical partitions | Show partition definitions, leader/follower placement and a confirmed write after stopping one broker. Be explicit: RabbitMQ Streams **do not guarantee explicit fsync per publisher confirmation**; a quorum-queue design has different durability guarantees. |
| Operational distributed database | **Apache CouchDB, 3 nodes**, `n=3`, verified shard assignment, `w=2/r=2` for correctness-critical document operations | CockroachDB, Cassandra | Show real `_membership`, shard replicas, valid single-node failure, deterministic logical-dose uniqueness, durable per-UUID receipt outcomes and 100 concurrent-edit resolution. CouchDB does **not** guarantee multi-document SQL transactions. |
| Ingestion and consumer | FastAPI + Python | Node/Express | Whole-batch successful ACK only after broker durable confirmation for each accepted UUID; bounded retries and persistent consumer offsets after DB outcome. |
| Read/analytics | Incremental district aggregates + scoped FastAPI endpoints, lightweight dashboard | Redis-backed cache, Streamlit | E3 200 virtual users at 70/30 query mix; freshness ≤60s, audited scope enforcement, p95 read ≤2s design target. |
| Deployment/observability | Compose + structured CSV/JSON evidence + `docker stats` | Managed/test lab, Prometheus/Grafana | One-command cold start; mandatory independently stoppable replicas; no unmeasured resource claims. |

## Staged local experiments (technology approval only; **not** M4 E1–E6 results)

1. **Idle survey:** stop unrelated workloads *non-destructively* only after student chooses; record `docker stats --no-stream`, `docker system df` and macOS memory pressure. Do not delete Loyce/Floci volumes.
2. **Broker only:** start three broker nodes, create one vaccination super stream with **3 partitions** and verify **replicas** of each partition; stop one node, publish IDs and inspect confirm behavior and queue/stream replay; record CPU, RSS and disk I/O.
3. **DB only:** start three CouchDB nodes with a genuinely distributed cluster, create database with `n=3` and a justified `q`, check replica placement and effective read/write quorum; hard-stop one node, read back committed documents; record CPU and RSS.
4. **Joint memory test:** run both clusters concurrently, then add a minimal API/processor; capture peak memory pressure, any OOM exits, failed ACKs and p95. **No technology choice is approved just because six containers start.**
5. **Correctness gate:** replay one UUID; send two different UUIDs for the same logical dose; crash worker between canonical-dose persistence and receipt update; verify 100 concurrent edits with an explicit version policy and no lost ACK outcome after drain.
6. **Decision ADR:** retain selected versions, configuration, measured idle/load numbers, memory costs, tradeoffs and source citations. If failed, revisit candidates or permitted lab environment without silently reducing mandatory node/partition counts.

### Conditions for selecting CouchDB

- Distinguish **submission ID** (client UUID) from **canonical vaccination dose** (child, vaccine, dose). Reconciliation must account for an acknowledged UUID that legitimately becomes a rejected duplicate **without** counting it as another vaccination row.
- With separate receipt and canonical-dose documents there is no general cross-document atomic transaction. Define a recoverable deterministic write/replay protocol and demonstrate it under processor crashes; otherwise favour a distributed SQL store with required uniqueness and transactional semantics.
- CouchDB read/write quorum overlap is not equivalent to Raft or global serializability. The selected approach must be defensible under partitions, not merely return HTTP 201 during the happy path.
- Single-node container failure tests on the MacBook cannot demonstrate whole-host or AZ resilience.

## Authoritative sources to cite in completed report

- RabbitMQ, “Streams and Superstreams,” https://www.rabbitmq.com/docs/streams (stream partitioning, replicas, confirms and non-fsync qualification).
- RabbitMQ, “Consumer Acknowledgements and Publisher Confirms,” https://www.rabbitmq.com/docs/confirms (compare quorum-queue confirms).
- Apache CouchDB, “Shard Management,” https://docs.couchdb.org/en/stable/cluster/sharding.html (n, r, w and shard distribution).
- Apache CouchDB, “Cluster Setup,” https://docs.couchdb.org/en/stable/setup/cluster.html (cluster formation).
- Cockroach Labs, “Licensing FAQs,” https://www.cockroachlabs.com/docs/stable/licensing-faqs (verify exact development rights before considering multi-node self-hosted use).
- Exam paper, Part B Milestone 2 and Annexes A–C (primary requirements).

**No benchmarks have yet been run and no final broker/database was selected.**

## M2 completion — push and merge reminder

User-requested workflow at final M2 sign-off (not now):

1. Check official **Day 4** Moodle deadline; finalise the maximum-six-page technology selection report, five required content areas, tool-labelled diagram, IEEE citations and AI-use disclosure; submit the milestone by its actual deadline.
2. Verify no local secrets or raw synthetic evidence files are tracked; `git status`, commit, and `git push origin agume`.
3. Open a GitHub pull request with **base: main**, **compare: agume**; inspect changes and any conflicts; merge only after approval.
4. Verify updated remote main branch. The `m3-prototype` tag is **Day 7 M3 freeze**, not a M2 tag; create it only at prototype readiness.
