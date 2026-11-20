# National Immunisation Data Hub (NIDH)

DSC3219 — Cloud and Distributed Systems | Uganda Christian University | Advent 2026

**Status: documentation foundation only. No prototype, benchmark, fault tolerance, or production security claims have been demonstrated.** The repository is for an individual examination. The exam paper and Moodle announcements are the authoritative specifications.

## Project documentation

- [Project roadmap and deadline gates](docs/PROJECT_ROADMAP.md)
- [ADR-001: approved-in-principle AWS EC2 + Docker Compose hosting](docs/decisions/ADR-001-prototype-hosting.md)
- [AWS examination deployment and testing readiness plan](docs/milestone-3/AWS_EXECUTION_PLAN.md)
- [Milestone 1 requirements and mark traceability](docs/milestone-1/REQUIREMENTS_MATRIX.md)
- [Provisional architecture and Mermaid diagrams](docs/milestone-1/ARCHITECTURE_DRAFT.md)
- [Editable Milestone 1 draw.io diagrams](docs/milestone-1/diagrams/README.md)
- [Milestone 1 data model draft](docs/milestone-1/DATA_MODEL_DRAFT.md)
- [Availability and disaster recovery worksheet](docs/milestone-1/AVAILABILITY_AND_DR_WORKSHEET.md)
- [ADR-002: candidate two-layer replication strategy](docs/decisions/ADR-002-replication-strategy.md)
- [Five pilot failures and test plan](docs/milestone-1/FAILURE_AND_TEST_MAP.md)
- [Working capacity arithmetic](docs/milestone-1/CAPACITY_WORKSHEET.md)
- [IEEE source register](docs/references/REFERENCE_REGISTER.md)
- [AI-use declaration template](docs/ai-use/DECLARATION_TEMPLATE.md)
- [Individual contributions](CONTRIBUTIONS.md)
- [Third-party material register](THIRD_PARTY.md)

## Milestone schedule

M1 Day 3; M2 Day 4; M3 freeze/tag `m3-prototype` Day 7; M4 supervised Days 8–9 and logs Day 11; M5 report Day 13 and panel Day 14. **Actual Day 1 and slots must be checked on Moodle.**

## Rules and boundaries

- Only **wholly synthetic** children, IDs, caregivers, facilities and sensor data; no real messages or calls (SMS is mock only).
- All significant AI assistance must be declared in **each** milestone submission; analysis, conclusions and recommendations must be the student's own. No AI in supervised sessions or panel questioning.
- Technical statements need verified sources and IEEE citations; experimental claims need captured logs and measured evidence.
- Values must be marked **Measured**, **Calculated**, or **Assumed**.
- Do not commit secrets or generated dataset/database volumes; secure deletion and a signed declaration are required after the panel.

## Upcoming implementation

Hosting direction approved in principle: **AWS EC2 Linux VM + Docker Compose**, with MacBook as a development/fallback machine; resource sizing, credit eligibility and AWS costs still require verification. The broker, database, other technologies and single start command are **not yet chosen**. After the student verifies and approves M1/M2 design decisions, the repository can gain Docker configuration, ingestion API, replicated message cluster, processing workers, 3-node database, read API/dashboard, synthetic generator and monitoring. The selected tools must fit local resources and the exam's explicit replication/fault-test requirements.
