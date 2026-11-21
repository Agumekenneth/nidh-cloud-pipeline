# DSC3219 | NIDH Milestone 2 — Technology Selection and Value Justification

**Status: submission draft, not submitted.** Full six-page, typeset PDF and a separate vector architecture figure were generated in the conversation on 22 November 2026; this Markdown file is the **editable companion synopsis**, not a byte-for-byte copy of that PDF. All claims below identify whether the evidence is measured or a design/price assumption.

## 1. Stack summary (technology choices)

| Layer | Proposed technology | Why / evidence |
|---|---|---|
| Offline tablets and SMS/USSD | HTTPS batch sync, synthetic UUIDv4 identities, mock gateway | Recoverable retry, no live patient data |
| Ingestion gateway | Python 3.12 + FastAPI / Pydantic | Batch validation, API ACK **after all accepted records have received RabbitMQ quorum publisher confirms**; proposed |
| Vaccination broker | **RabbitMQ 4.3.8**, `x-modulus-hash` + 3 durable quorum queues | **Measured:** three voting replicas in each partition; 60/60 positive publisher-confirm calls and stable 22/20/18 event routing |
| Sensor traffic | Separate RabbitMQ sensor queue(s) and worker | Isolates lower-priority sensor volume; **not yet implemented** |
| Processor and reject store | Python consumer, bounded retries, manual consumer ACK, SQL reject table | At-least-once outcomes and error auditing; **proposed** |
| Operational distributed DB | **CockroachDB v26.2.12**, three replicas on three nodes | **Measured:** three live nodes, Raft range 82/83 voting replicas `{1,2,3}`, SQL unique key, atomic receipts, graceful leaseholder-outage transaction |
| Analytics/cache | CockroachDB incremental district aggregate + in-process TTL cache | Prevent heavy public reads blocking ingestion; **proposed** |
| Read path | FastAPI + minimal HTML/JS dashboard | Two enforced read roles, district scope, read audit; **not yet implemented** |
| Coordination | Built-in RabbitMQ and CockroachDB Raft | No separate ZooKeeper required |
| Orchestration | Local Docker Compose; conceptual three-AZ AWS production | Six-node pilot runs on one Mac; **not physically multi-AZ** |
| Monitoring | Structured JSON/CSV, health endpoints, `docker stats`, load-generator logs | Lightweight evidence suitable for supervised cold-start |
| Security and CI/CD | TLS/RBAC/audit design, encrypted-at-rest production volumes, GitHub Actions | Requirements, not production controls already deployed |

## 2. Critical comparisons (five decisions)

### A. Messaging — RabbitMQ quorum queues versus Apache Kafka

| Test dimension | RabbitMQ quorum queues (preferred) | Kafka partitions |
|---|---|---|
| Consistency/ACK | Raft majority publisher confirms; application consumers still at-least-once | Replicated topics, `acks=all`, minimum ISR |
| Throughput | Disk-heavy; load benchmarks still required | High stream throughput; overhead to measure |
| Operations | Three RabbitMQ containers, three hash-routed queues already validated | Brokers/controllers and partition/ISR tuning |
| Licensing | Open-source RabbitMQ; third-party notices required | Apache Kafka open-source |
| Skills | Student ran Pika 1.5.0 publisher smoke/failure tests | Additional Kafka-client/KRaft operations |
| Cost | Measured broker idle ≈0.36–0.38 GiB aggregate initially | Unmeasured on this laptop; potentially more processes |
| Choice | **RabbitMQ** because replica placement, 60/60 confirms, SIGKILL survival, UUID retention and full recovery were actually demonstrated | Comparator, not built |

### B. Operational store — CockroachDB versus Apache CouchDB

| Dimension | CockroachDB (preferred) | CouchDB |
|---|---|---|
| Consistency | Serializable, multi-row SQL transactions and `UNIQUE(child_id,vaccine_code,dose_no)` | Per-document revision model; no equivalent generic multi-document SQL transaction |
| Throughput | SQL indexes and partitioned replicated ranges; stress test pending | Document store; application conflict protocol required |
| Operations | 3-node Raft group, SQL transaction retries, license monitoring | 3-node cluster sharding/quorums; app-side receipt recovery |
| Licensing | **Government production cannot use Enterprise Free**; vendor quote needed | Apache 2.0; easier licence model |
| Skills | SQL/Python and explicit transaction semantics familiar | HTTP/JSON familiar, custom uniqueness workflow more complex |
| Cost | Measured DB memory 1,077.2 MiB after initialization; licensing risk | Local CouchDB experiment removed before clustering; no comparative resource benchmark |
| Choice | **CockroachDB** due exact receipt/dose integrity and successful single-node transaction | Rejected primary, retained as fallback if production licensing exceeds budget |

### C. API — FastAPI/Python versus Express/Node.js

Consistency/ACK: both need explicit broker-confirm and DB transaction boundaries. Throughput: unbenchmarked for either. Operations: Python aligns with generator, analysis and SQL client; Express adds runtime/dependency split. Licensing: both are open source; compute costs depend on measured capacity. Skills: both familiar; Python preferred to minimize stack fragmentation. **Choice: FastAPI/Python**.

### D. Read layer — FastAPI/HTML/JS versus Streamlit

Consistency: scoped read endpoints, pre-aggregated views and TTL control are easiest to audit with FastAPI. Throughput: E3's 200 virtual users remains unmeasured. Operations: lightweight HTML+API avoids Streamlit session overhead. Licensing: both open source; separate Streamlit service adds resource requirements. Skills: FastAPI/JS and Streamlit known. **Choice: FastAPI plus minimal HTML/JS**, pending RBAC and read performance.

### E. Orchestration/monitoring — Compose+structured logs versus local Kubernetes+Prometheus/Grafana

Consistency: orchestration does not replace Raft, message IDs or receipts. Throughput: structured logs suffice for E1–E6 measures; overhead must be measured. Operations: Docker Compose simpler, reproducible and already exercised on student's host. Licensing: both free to use; more services imply more compute/memory and operational cost. Skills: student uses Compose successfully. **Choice: Compose + lightweight metrics**, add observability tools only if evidence requires.

## 3. Risk -> technology feature -> proof

| M1 risk | Feature | Evidence / later acceptance |
|---|---|---|
| Broker failure and zero-loss single-fault ACKs | RabbitMQ durable 3-replica quorum queues, publisher confirms | **Measured:** 60/60 confirms, 60/60 UUIDs retained after graceful shutdown and SIGKILL; **pending:** 20 Annex C D1 tests + DB reconciliation |
| Network split | Raft majority on broker and DB | 2-of-3 single-node survival demonstrated; F5 network partition pending |
| Duplicate vaccination | CockroachDB `UNIQUE` logical dose + UUID receipts | **Measured:** 1 dose, 2 receipts, rollback zero; 100 concurrent edits still pending |
| Planned downtime / failed DB leaseholder | CockroachDB 3-voter range + automatic lease movement | **Measured:** roach1 stopped; roach2 committed vaccination and receipt; roach1 recovered and all nodes live |
| Sensor queues blocking critical writes | Separate queue and processing quota | Design only; E1/E2 pending |
| Hot district | Hash by stable child key instead of district | 22/20/18 messages by partition measured; 20%-hot-district test pending |
| Heavy analytical reads | Cached district aggregates and capped analyst reads | Design only; E3 pending |
| Regional disaster recovery | Three-AZ primary + asynchronous copy and recovery runbook | Design only, not demonstrated on MacBook |
| Wrong timestamps | Compare device_ts and server timestamp | Design only |
| Privacy | TLS, RBAC, district scope, audit, mock SMS | Security hardening and tests pending |

**Measured memory:** After initializing the local CockroachDB cluster, CockroachDB 3 nodes = 1,077.2 MiB; RabbitMQ 3 nodes = 366.5 MiB; other existing containers = 276.4 MiB; all container readings summed = **1,720.1 MiB**. This is one snapshot and does not establish peak capacity. The host has 2 physical cores/4 logical threads, 16 GiB RAM, Docker VM ≈7.66 GiB.

## 4. Gross monthly production cost — explicitly ASSUMED

**Region:** AWS Africa (Cape Town) `af-south-1`, three AZs. **Basis:** 730 hours/month, self-managed broker, distributed DB and application services. This is a planning envelope, **NOT an AWS Pricing Calculator quote**. AWS public documentation supports regional compute, EBS, traffic and monitoring line-item categories, *not these assumed rates*. Each value must be replaced with a regional quote to assert budget compliance.

| Assumed cost category | Formula | USD/month |
|---|---|---:|
| 3 RabbitMQ VMs | 3 × $0.42/h × 730 | 919.80 |
| 3 CockroachDB VMs | 3 × $0.65/h × 730 | 1,423.50 |
| 3 ingestion API nodes | 3 × $0.22/h × 730 | 481.80 |
| 3 worker nodes | 3 × $0.22/h × 730 | 481.80 |
| 3 read/cache nodes | 3 × $0.21/h × 730 | 459.90 |
| 2 monitoring/security nodes | 2 × $0.20/h × 730 | 292.00 |
| Encrypted block storage | 1,600 GB × $0.15 | 240.00 |
| S3 object store | 1,500 GB × $0.04 | 60.00 |
| Backups/snapshots | 1,500 GB × $0.10 | 150.00 |
| Internet egress | 3,000 GB × $0.17 | 510.00 |
| Cross-AZ network | 8,000 GB × $0.035 | 280.00 |
| NAT (3 gateways + 1 TB) | 3 × $0.10/h × 730 + $100 | 319.00 |
| Two load balancers and LCU allowance | 2 × $0.07/h × 730 + $180 | 282.20 |
| Logs/KMS/DNS/WAF/monitoring | Allowance | 350.00 |
| Regional DR reserve | Allowance | 350.00 |
| **Commercial DB license placeholder** | **Unverified** | **500.00** |
| **Total (calculated, conditional)** | | **7,100.00** |
| Exam ceiling | | 8,000.00 |
| **Headroom** | 8,000 − 7,100 | **900 (11.25%)** |

**Major limitation:** Cockroach Labs explicitly says government entities do not qualify for Enterprise Free. If the actual commercial license fee is more than $1,400/month (the $500 placeholder plus $900 headroom), the model breaches the limit even before other rates change. A vendor quote, region-specific calculator export and data-residency approval are required before treating this as an approved production architecture.

## 5. Data-protection and implementation limits

Uganda's Data Protection and Privacy Act 2019 covers child health information; data stored abroad requires a legally justified cross-border transfer. Africa (Cape Town) hosting is not automatically lawful. A real deployment needs documented controller/processor obligations, TLS between all applicable components, encryption at rest, least-privilege district/national RBAC, audit records, secure secrets and backup controls. The **current lab uses CockroachDB `--insecure`**, so only Annex B wholly synthetic records are permitted; mock SMS is mandatory. Local Docker replicas on one host do **not** demonstrate three-zone fault tolerance.

M2 deliverables: this <=6-page report and an accompanying tool-labelled production architecture diagram. **Moodle Day 4 release-date mapping not verified**; GitHub commits are not a Moodle submission. Full API/worker/read-path implementation, M3 `m3-prototype` tag, M4 E1–E6 and Annex C tests are still pending.

## 6. Verified primary references (IEEE style, access 22 Nov 2026)

[1] Uganda Christian University, *DSC3219 Cloud and Distributed Systems: Advent 2026 Examination*, Parts A–C and Annexes A–C, 2026.  
[2] RabbitMQ, “Quorum Queues.” Available: https://www.rabbitmq.com/docs/quorum-queues.  
[3] RabbitMQ, “Modulus Hash Exchange.” Available: https://www.rabbitmq.com/docs/modulus-hash-exchange.  
[4] Cockroach Labs, “Developer Basics,” v26.2. Available: https://www.cockroachlabs.com/docs/v26.2/developer-basics.  
[5] Cockroach Labs, “Licensing FAQs,” v26.2. Available: https://www.cockroachlabs.com/docs/v26.2/licensing-faqs.  
[6] AWS, “AWS Regions.” Available: https://docs.aws.amazon.com/global-infrastructure/latest/regions/aws-regions.html.  
[7] AWS, “Generating Amazon EC2 estimates.” Available: https://docs.aws.amazon.com/pricing-calculator/latest/userguide/ec2-estimates.html.  
[8] AWS, “Amazon EBS Pricing.” Available: https://aws.amazon.com/ebs/pricing/.  
[9] Apache Kafka, “Topic Configs.” Available: https://kafka.apache.org/44/configuration/topic-configs/.  
[10] Apache CouchDB, “Bulk Documents Transaction Semantics.” Available: https://docs.couchdb.org/en/stable/api/database/bulk-api.html.  
[11] Republic of Uganda, *Data Protection and Privacy Act, 2019*, sec. 19. Available: https://ulii.org/en/akn/ug/act/2019/9/eng@2023-12-31.

**AI-use declaration for review:** OpenAI ChatGPT assisted with drafting, compiling and checking the M2 report, diagram and source references. I reviewed the technical content, performed the stated local tests and take responsibility for the submitted work.

**Student approval still required:** Confirm technology trade-offs, AWS and CockroachDB quotes, legal assertions, diagram and actual Moodle deadline before submission.
