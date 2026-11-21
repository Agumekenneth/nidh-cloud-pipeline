# Technical reference register — IEEE citations (working)

> References below point to primary papers, vendor docs, and official Ugandan legal sources. **Numbers are provisional placeholders**: assign final IEEE [1], [2], ... based on **first appearance in the actual submission**, not this register. Check the exact publication version, access date, claim, and bibliographic formatting before submission.

| ID | Source and URL | Supports | Verification / limitation |
|---|---|---|---|
| SRC-01 | D. Ongaro and J. Ousterhout, “In Search of an Understandable Consensus Algorithm,” *2014 USENIX Annual Technical Conference*, 2014. https://www.usenix.org/conference/atc14/technical-sessions/presentation/ongaro | Raft replicated logs, leader election, consistency/safety under partition | Conference paper verified; do not imply every consensus implementation is Raft |
| SRC-02 | RabbitMQ, “Quorum Queues,” official docs. https://www.rabbitmq.com/docs/quorum-queues | Replicated quorum queues, publisher confirmations and fault limitations | Product documentation; version and configuration matter; not yet selected |
| SRC-03 | RabbitMQ, “Publishers,” official docs. https://www.rabbitmq.com/docs/publishers | Publisher confirms and delivery/ACK boundaries | Check specific queue kind and durability settings |
| SRC-04 | Cockroach Labs, “Developer Basics,” official docs. https://www.cockroachlabs.com/docs/stable/developer-basics.html | Distributed DB candidate, ACID transactions, serializable behavior | Vendor documentation, **candidate** only; check resource/license limitations and selected product version |
| SRC-05 | Parliament of Uganda, “Acts 2019,” official legislative repository. https://web.parliament.go.ug/acts/acts-2019 | Official provenance of Data Protection and Privacy Act, 2019 | Cite actual Act text, relevant sections, and version in privacy discussion |
| SRC-06 | Uganda Law Reform Commission, “Laws of Uganda: Data Protection and Privacy Act,” official repository. https://publications.ulrc.go.ug/laws-of-uganda/19/acts/218 | Ugandan data-protection legislation | Check precise wording of relevant legal provisions; this is not a substitute for legal analysis |

## Source-to-claim workflow
1. Write the precise architectural claim (e.g., “confirmed replicated queue publication survives a single node failure under specified quorum assumptions”).
2. Confirm **this exact source** and technology version supports the claim, including caveats.
3. Number IEEE citations by first appearance in the respective final report.
4. For vendor prices/benchmarks, record **region, product tier, measurement unit, date consulted, and full calculation**.
5. Source the user's own experimental observations to raw evidence logs (not external papers).
6. Keep the AI-use declaration separate: AI is **not** a reference authority.

## Unverified references still required
- [ ] Queue/broker alternative and current licensing.
- [ ] Operational datastore alternative and current licensing.
- [ ] Cache, monitoring, TLS, orchestration, data-at-rest technical documentation.
- [ ] Directly checked regional hosting and infrastructure pricing.
- [ ] Authoritative data-hosting and applicable data protection provisions.
- [ ] Additional foundational scholarly references for failure detection, consistency and partition trade-offs.

**Exam citation rule:** IEEE style; significant AI assistance declared in each milestone; third-party code/configuration provenance in `THIRD_PARTY.md`.

## AWS hosting references added for ADR-001 (2026-11-20)

| ID | Source and URL | Supports | Verification / limitation |
|---|---|---|---|
| SRC-07 | Amazon Web Services, “General purpose instances,” *Amazon EC2 Instance Types*. https://docs.aws.amazon.com/ec2/latest/instancetypes/gp.html | EC2 instance characteristics; candidate m6i.2xlarge 8 vCPUs / 32 GiB | Confirm exact instance/region availability and allocation; sizing is **Assumed**, not measured |
| SRC-08 | Amazon Web Services, “Regions and Zones,” *Amazon EC2 User Guide*. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-regions-availability-zones.html | Availability Zone concept and independent production fault domains | One EC2 host with Docker containers is **not** a multi-zone deployment |
| SRC-09 | Amazon Web Services, “Managing your costs with AWS Budgets,” *AWS Billing and Cost Management*. https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html | Budgets and alert mechanics | Notifications are **not** a guaranteed spending cap |
| SRC-10 | Amazon Web Services, “Amazon EC2 instance lifecycle,” *Amazon EC2 User Guide*. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html | Compute stop/start billing and lifecycle distinctions | Attached EBS volumes may continue to incur charges after compute stops |

**AWS cost figures:** Deliberately not committed here. Before provisioning and before M2 submission, retrieve dated, region-specific unit pricing including EC2/EBS/IPv4/transfer/monitoring. AWS promotional credit is not a deduction from the exam's **gross** USD 8,000/month architecture estimate.

## Local Docker hosting references added for ADR-003 (2026-11-20)

| ID | Source and URL | Supports | Verification / limitation |
|---|---|---|---|
| SRC-11 | Docker, “Change your Docker Desktop settings.” https://docs.docker.com/desktop/settings-and-maintenance/settings/ | Docker Desktop CPU/memory allocation and settings | Must inspect actual Intel Mac/Docker version and OS compatibility; not proof of performance |
| SRC-12 | Docker, “docker compose down.” https://docs.docker.com/reference/cli/docker/compose/down/ | Compose stopping/removing containers, networks and named volumes using `--volumes` | **Destructive; execute only after panel/evidence retention**; bind mounts and copies need separate cleanup |

**Deployment note:** The current examination prototype targets a local MacBook (ADR-003). AWS sources remain available for the *production* multi-AZ design and for the superseded ADR-001 historical comparison. Only cite sources that directly support the claim in the actual submission.
