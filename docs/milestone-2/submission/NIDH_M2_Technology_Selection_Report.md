# NIDH — Milestone 2: Technology Selection and Value Justification

**Course:** DSC3219 Cloud and Distributed Systems · **Examination:** Advent 2026  
**Selected technology stack:** RabbitMQ 4.3.8 quorum queues + CockroachDB v26.2.12 · **Pilot:** MacBook Pro / Docker Compose

## 1. One-page technology stack summary

| Layer | Selected or proposed tool | Value against NIDH requirements | Evidence level |
|:--|:--|:--|:--|
| Offline/mobile gateway | HTTPS batch endpoint with client UUIDv4 and synthetic SMS/USSD adapter | Retry without creating new submission identities | **Design** |
| Ingestion API | Python 3.12 + FastAPI / Pydantic | Validate up to 500 records/batch; ACK only after **all accepted** messages get quorum publisher confirmations | **Proposed** |
| Vaccination messaging | RabbitMQ 4.3.8; `x-modulus-hash`; 3 durable quorum queues | Stable child-key routing; 3 logical partitions, 3 voting replicas each [2], [3] | **Measured topology** |
| Sensor messaging | Separate RabbitMQ sensor queues, worker and back-pressure settings | Prevent 53 readings/s national sensor traffic from blocking vaccination processing | **Design** |
| Processor / rejects | Python consumer with manual ACK, bounded retry and reject table | At-least-once handling, validation and idempotent outcomes | **Proposed** |
| Operational database | CockroachDB v26.2.12, 3 nodes | Raft-replicated SQL, serializable transactions, unique logical-dose constraint [4] | **Measured range/SQL** |
| Analytics/read store | CockroachDB aggregate tables, updated incrementally | Avoid full scans on critical write path | **Proposed** |
| Cache | In-process TTL cache for public aggregates | Fast repeated district/national summary reads; explicit 60-second refresh budget | **Proposed** |
| Read API / dashboard | FastAPI + lightweight HTML/JavaScript | Two enforced access roles, audited reads and minimal demonstration | **Proposed** |
| Coordination | Built-in RabbitMQ and CockroachDB Raft consensus | Avoid a separate ZooKeeper/etcd service in the pilot | **Documented** |
| Orchestration / hosting | Docker Compose locally; conceptual AWS 3-AZ production | Reproducible prototype; independent production failure zones [6] | **Local measured / cloud assumed** |
| Metrics/security/CI | JSON/CSV evidence, `docker stats`, health endpoints; TLS/RBAC plan; GitHub Actions | Measure ACKs, queue lag, p95, error rates; auditable changes | **Partly implemented** |

**Scope boundary.** The MacBook physically hosts all six replicated broker/database containers; this demonstrates *logical* node redundancy, not separate power, network, or availability-zone failure domains. The system must use wholly synthetic data, mock SMS and declared AI assistance [1]. Three RabbitMQ partitions and three database nodes have been demonstrated, but **the ingestion API, processor, sensor path, read roles and full end-to-end prototype are not yet implemented or validated**.

<div class="page-break"></div>

## 2. Critical technology comparisons — infrastructure

**Decision A: Messaging — RabbitMQ quorum queues (selected pilot) vs Apache Kafka.**

| Criterion | RabbitMQ quorum queues + hash exchange | Kafka replicated topic partitions |
|:--|:--|:--|
| Consistency / ACK | Raft majority publisher confirms; manual consumer ACKs; replay possible [2] | `acks=all` and min in-sync replicas with replicated partition logs [9] |
| Throughput | Suitable for modest partitioned writes; disk-heavy, must measure at 815/k peak | High sustained stream throughput; suitable for heavier replay/analytics |
| Operations | Three brokers, three quorum queues; proven simple Docker setup | Brokers/controllers, topic configs and ISR monitoring add operations |
| Licensing | Open-source RabbitMQ; check image and client licences in THIRD_PARTY | Apache Kafka is Apache-licensed; document vendor/image choices |
| Skills | Python Pika pilot completed; low new tooling burden | Requires Kafka client and KRaft operations learning |
| Cost / decision | Low observed idle RAM; **60/60** confirms and node-failure UUID recovery measured. **Choose RabbitMQ** | Potentially greater CPU/RAM footprint on a 2-core host; retain fallback |

**Decision B: Distributed operational database — CockroachDB (selected pilot) vs CouchDB.**

| Criterion | CockroachDB distributed SQL | Apache CouchDB clustered documents |
|:--|:--|:--|
| Consistency | Serializable ACID SQL, `UNIQUE` constraint and atomic receipt+dose writes [4] | Document revision conflicts; bulk updates are not cross-document ACID [10] |
| Throughput | SQL indexes and range distribution; must benchmark under real load | Flexible document throughput; app-managed logical uniqueness |
| Operations | Three-node Raft replication, transaction retries, schema/lease monitoring | Document partition, revision management, receipt/dose crash recovery |
| Licensing | **Enterprise Free academic eligibility is conditional; government deployments require paid licence** [5] | Apache 2.0; simpler licensing, but complex application correctness |
| Skills | Familiar SQL/Python drivers; requires handling serialization retries | HTTP/JSON familiar; custom conflict and receipt protocol required |
| Cost / decision | **Three-voter range 83, sequential uniqueness and node-stop transaction verified**. Choose for integrity; cost/licence risk | Potentially lower operations on small hosts, but data-integrity complexity; rejected for primary pilot |

**Selection rule:** A confirmed broker message must not be confused with a database commit. The API success response occurs only after confirmed acceptance by the replicated broker; the worker later uses CockroachDB transactions to record each submitted UUID's durable outcome and at most one canonical `(child_id, vaccine_code, dose_no)` record. Full sent/ACK/DB reconciliation is an M3/M4 implementation obligation, not a measured result today [1].

<div class="page-break"></div>

## 3. Critical technology comparisons — application and operations

**Decision C: API and processor — Python/FastAPI (preferred) vs Node.js/Express.**

| Assessment | FastAPI + Python | Express + Node.js |
|:--|:--|:--|
| Consistency / throughput | Explicit quorum-confirm handling; async HTTP, but blocking Pika must be isolated; throughput unmeasured | Explicit confirms also required; asynchronous event loop, throughput unmeasured |
| Operations / skills | Same language as generator, SQL validation and experiment scripts; fewer runtime types | User has JS experience; adds separate runtime and dependency audit |
| Licence / cost | Open-source framework; negligible licence cost; compute based on measured capacity | Open-source framework; similar expected compute, more duplicated dependencies |
| Decision | **FastAPI chosen** for one language across API, worker, generator | Valid alternative; no proven benchmark advantage for this exam |

**Decision D: Read path — lightweight FastAPI + HTML/JS vs Streamlit.**

| Assessment | FastAPI + HTML/JS | Streamlit |
|:--|:--|:--|
| Consistency / throughput | Fixed read endpoints, district-scope checks, pre-aggregated views, short TTL; 200-user test pending | Simple interactive dashboard, but session load and role isolation need more care |
| Operations / skills | Small deployable service; direct auditable read APIs; Python/JS already used | Rapid UI demos; extra application/session resources |
| Licence / cost | Open-source, share API deployment pool; cache is in-process | Open-source but separate process footprint and potential scaling costs |
| Decision | **FastAPI + HTML/JS** for a simple, testable read path | Alternative if faster visual prototyping outweighs resource cost |

**Decision E: Deployment and measurement — Docker Compose + structured metrics vs Kubernetes + full Prometheus/Grafana.**

| Assessment | Docker Compose + JSON/CSV evidence | Local Kubernetes + Prometheus/Grafana |
|:--|:--|:--|
| Consistency / throughput | Does not change consensus; can record per-request latency, ACK logs, memory and queue lag | Better long-running metrics and service discovery; does not fix lost records |
| Operations / skills | One-command, fewer services on 2 physical cores; CLI-based fault control | More resource/administrative overhead for short supervised session |
| Licence / cost | Open tools; lowest local hardware burden | Open tools but more compute, memory and maintenance |
| Decision | **Compose + lightweight metrics** for the exam; maintain reproducible logs | Introduce only if measurement needs justify extra workload |

**Five decisions compared:** messaging, operational database, ingestion runtime, read path, deployment/observability. Criteria include consistency, throughput, operations, licensing, skills and costs. “Chosen” means architecture choice for development, **not** that every component has passed M4 acceptance tests.

<div class="page-break"></div>

## 4. Risk-to-tool traceability and verified feasibility

| Milestone 1 risk or target | Selected mechanism / tool | Exact acceptance evidence or later test |
|:--|:--|:--|
| Single broker crash, RPO=0 for API-ACKed records | 3 RabbitMQ quorum queue voting replicas; publisher confirms | **Measured:** 60/60 confirms, 3 partitions, graceful and SIGKILL broker-failure UUID recovery; **later:** 20 D1 repeated kills + DB reconciliation |
| Network split / split-brain | Raft majorities in broker/database; reject writes without quorum | **Partly demonstrated:** two-of-three survival; **later:** controlled network partition (E4/F5) |
| Duplicate dose, retry storm | UUID receipts, CockroachDB unique logical-dose key, bounded exponential backoff | **Measured:** sequential 1 canonical dose/2 receipts, zero rollback leaks; **later:** 3% replay and 100 concurrent edits (E6) |
| Disk saturation, planned outage | Distributed replicas, capacity alerts, rolling restart | **Measured:** one broker SIGKILL and one graceful DB-node stop/restart; **later:** E5 under continuous ingestion |
| Sensor blocking vaccinations | Separate sensor queues and worker capacity/reservations | **Design only:** E1/E2 concurrent vaccine/sensor load |
| Hot district partition | Hash by stable child key rather than district; inspect queue skew | **Measured:** 22/20/18 routing over 60 synthetic events; **later:** 20% hot-district stress |
| Heavy reads delaying writes | Read aggregates, cache, rate-limited analyst queries | **Design only:** E3 200 virtual users concurrently with E1 |
| Incorrect timestamps | Preserve device_ts and server-received time; validate clock drift | **Planned:** Annex B generator with skew and validation |
| Privacy and unauthorized reads | TLS, two read roles, district isolation, audit, mock SMS | **Planned:** M3 read-role tests and access-control evidence |
| Regional outage | Three-AZ primary + independent-region journal/backups | **Design only:** regional RPO <=5 min/RTO <=4 h requires measured replication/copy lag and runbook |

**Student-provided measured evidence (21 Nov 2026).** RabbitMQ 4.3.8: three healthy members; three quorum partitions, each with three voter replicas; 60 positive publishes distributed 22/20/18; 60 acknowledged UUIDs recovered without duplicates after graceful shutdown and after one SIGKILL. CockroachDB 26.2.12: three live nodes; range 82/83 voting replicas `{1,2,3}`; sequential uniqueness and transaction rollback checks passed; with node 1 stopped, node 2 committed a new vaccination and receipt; after restart all three nodes were live and records remained readable. Joint infrastructure memory snapshot after DB initialization: CockroachDB 1,077.2 MiB + RabbitMQ 366.5 MiB + other containers 276.4 MiB = **1,720.1 MiB** (about **1.68 GiB**, **measured at one instant**). No full-path latency, national throughput or annual uptime was measured.

<div class="page-break"></div>

## 5. Production infrastructure cost model (USD/month)

**Cost basis:** *Assumed* self-managed AWS `af-south-1` (Cape Town) deployment across three Availability Zones; 730 hours/month and a disaster-recovery reserve. All unit prices are **Assumed estimates**, not vendor quotations; calculated totals are marked separately. The $8,000/month ceiling is **Given** by the examination [1], and AWS service categories are supported by [6]–[8]. The local MacBook cost is excluded from the production infrastructure estimate.

| Item / basis (all assumed) | Calculation | USD/mo |
|:--|--:|--:|
| Broker: 3 compute nodes | 3 × $0.42/h × 730h | 919.80 |
| CockroachDB: 3 compute nodes | 3 × $0.65/h × 730h | 1,423.50 |
| Ingestion API: 3 nodes | 3 × $0.22/h × 730h | 481.80 |
| Processing/sensor workers: 3 nodes | 3 × $0.22/h × 730h | 481.80 |
| Read/aggregate/cache: 3 nodes | 3 × $0.21/h × 730h | 459.90 |
| Monitoring / security: 2 nodes | 2 × $0.20/h × 730h | 292.00 |
| Encrypted block storage (1,600 GB) | 1,600 × $0.15/GB-mo | 240.00 |
| Object storage (1,500 GB) | 1,500 × $0.04/GB-mo | 60.00 |
| Snapshots / incremental backup (1,500 GB) | 1,500 × $0.10/GB-mo | 150.00 |
| Internet egress (3,000 GB) | 3,000 × $0.17/GB | 510.00 |
| Inter-AZ data transfer (8,000 GB) | 8,000 × $0.035/GB | 280.00 |
| NAT gateways | 3 × $0.10/h × 730 + 1,000 GB × $0.10 | 319.00 |
| Load balancers and processing | 2 × $0.07/h × 730 + $180 usage | 282.20 |
| Logs, DNS, KMS, WAF / monitoring | Fixed assumed allowance | 350.00 |
| Regional recovery / cold standby reserve | Fixed assumed allowance | 350.00 |
| **Commercial DB licence (Assumed allowance)** | $500 monthly planning allowance | **500.00** |
| **Gross monthly total (Calculated)** | Sum of all lines | **7,100.00** |
| **Budget ceiling (Given)** | Examination constraint | **8,000.00** |
| **Headroom (Calculated)** | $8,000 − $7,100 | **900.00 (11.25%)** |

**Cost sensitivity and trade-off.** The calculated cost is below the ceiling **under the stated assumptions only**. The $500/month CockroachDB licence is an assumed allowance, not an established commercial price. Cockroach Labs states that government entities do **not** qualify for Enterprise Free [5]. If the commercial licence exceeds $1,400/month (the $500 allowance plus $900 headroom), with other assumptions unchanged, the model exceeds the ceiling; a lower-cost database or revised capacity plan would then be needed. National raw ingestion is approximately 1.053 GB/day before replication and metadata; campaigns, retention and indexing require additional sizing [1].

<div class="page-break"></div>

## 6. Data protection, IEEE references and AI-use declaration

**Privacy and security.** Uganda's Data Protection and Privacy Act, 2019 applies to health information. Cross-border hosting requires a legally justified transfer: adequate equivalent protection or an applicable consent basis; a South African AWS region is **not automatically legally approved** [11]. For a real MoH deployment: determine controller/processor roles; perform legal/impact review; enforce encryption-in-transit between clients, APIs, broker and database; encrypt volumes/snapshots/backups at rest; use least-privilege RBAC (district officer sees only own district, national analyst aggregated access), auditable reads/writes, secrets management, retention and incident response. Prototype currently runs with CockroachDB `--insecure`; it is strictly synthetic-only and **not compliant production security**. Annex B requires synthetic `SYN-` identifiers, mock SMS, access controls and deletion after the panel [1].

**Selected IEEE-format references (online sources consulted 22 Nov 2026).**

[1] Uganda Christian University, *DSC3219 Cloud and Distributed Systems: Advent 2026 Examination*, Parts A–C and Annexes A–C, 2026.  
[2] RabbitMQ, “Quorum Queues,” *RabbitMQ Documentation*. [Online]. Available: https://www.rabbitmq.com/docs/quorum-queues. [Accessed: Nov. 22, 2026].  
[3] RabbitMQ, “Modulus Hash Exchange,” *RabbitMQ Documentation*. [Online]. Available: https://www.rabbitmq.com/docs/modulus-hash-exchange. [Accessed: Nov. 22, 2026].  
[4] Cockroach Labs, “Developer Basics,” *CockroachDB v26.2 Documentation*. [Online]. Available: https://www.cockroachlabs.com/docs/v26.2/developer-basics. [Accessed: Nov. 22, 2026].  
[5] Cockroach Labs, “Licensing FAQs,” *CockroachDB v26.2 Documentation*. [Online]. Available: https://www.cockroachlabs.com/docs/v26.2/licensing-faqs. [Accessed: Nov. 22, 2026].  
[6] Amazon Web Services, “AWS Regions,” *AWS Global Infrastructure*. [Online]. Available: https://docs.aws.amazon.com/global-infrastructure/latest/regions/aws-regions.html. [Accessed: Nov. 22, 2026].  
[7] Amazon Web Services, “Generating Amazon EC2 estimates,” *AWS Pricing Calculator User Guide*. [Online]. Available: https://docs.aws.amazon.com/pricing-calculator/latest/userguide/ec2-estimates.html. [Accessed: Nov. 22, 2026].  
[8] Amazon Web Services, “Amazon EBS Pricing,” *AWS*. [Online]. Available: https://aws.amazon.com/ebs/pricing/. [Accessed: Nov. 22, 2026].  
[9] Apache Software Foundation, “Topic Configs,” *Apache Kafka Documentation*. [Online]. Available: https://kafka.apache.org/44/configuration/topic-configs/. [Accessed: Nov. 22, 2026].  
[10] Apache Software Foundation, “Bulk Documents Transaction Semantics,” *Apache CouchDB 3.5 Documentation*. [Online]. Available: https://docs.couchdb.org/en/stable/api/database/bulk-api.html. [Accessed: Nov. 22, 2026].  
[11] Republic of Uganda, *Data Protection and Privacy Act, 2019*, Act 9 of 2019, sec. 19. [Online]. Available: https://ulii.org/en/akn/ug/act/2019/9/eng@2023-12-31. [Accessed: Nov. 22, 2026].

**AI-use declaration:** OpenAI ChatGPT assisted with drafting, compiling and checking this Milestone 2 report, diagram and source references. I reviewed the technical content, conducted the stated local tests and take responsibility for the submitted work.
