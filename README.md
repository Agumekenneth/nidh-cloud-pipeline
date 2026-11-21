# National Immunisation Data Hub (NIDH)

DSC3219 — Cloud and Distributed Systems | Uganda Christian University | Advent 2026

**Status: documentation foundation only. No prototype, benchmark, fault tolerance, or production security claims have been demonstrated.** The repository is for an individual examination. The exam paper and Moodle announcements are the authoritative specifications.

## Project documentation

- [Project roadmap and deadline gates](docs/PROJECT_ROADMAP.md)
- [ADR-003: current local MacBook + Docker Compose hosting decision](docs/decisions/ADR-003-local-examination-hosting.md)
- [Local deployment and test plan](docs/milestone-3/LOCAL_EXECUTION_PLAN.md)
- [Local machine Docker resource baseline](docs/milestone-3/LOCAL_RESOURCE_BASELINE.md)
- [ADR-001: superseded AWS hosting decision (historical)](docs/decisions/ADR-001-prototype-hosting.md)
- [Milestone 1 requirements and mark traceability](docs/milestone-1/REQUIREMENTS_MATRIX.md)
- [Provisional architecture and Mermaid diagrams](docs/milestone-1/ARCHITECTURE_DRAFT.md)
- [Editable Milestone 1 draw.io diagrams](docs/milestone-1/diagrams/README.md)
- [Milestone 1 design pack index and review checklist](docs/milestone-1/SUBMISSION_PACK_INDEX.md)
- [Milestone 1 one-page data model candidate](docs/milestone-1/DATA_MODEL_ONE_PAGE.md)
- [Milestone 1 one-page capacity candidate](docs/milestone-1/CAPACITY_ONE_PAGE.md)
- [Milestone 1 ACK and disaster recovery summary](docs/milestone-1/ACKNOWLEDGEMENT_AND_DR_SUMMARY.md)
- [Milestone 1 technical justification draft](docs/milestone-1/TECHNICAL_JUSTIFICATION_DRAFT.md)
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

Hosting direction revised and approved in principle: **local MacBook + Docker Compose**, with mandatory broker/database replica counts and local hardware feasibility checks. AWS deployment is not planned. The physical 2-core host is below Annex A's 4-core reference; smaller-hardware accommodations apply but must be justified. The broker, database, other technologies and single start command are **not yet chosen**. After the student verifies and approves M1/M2 design decisions, the repository can gain Docker configuration, ingestion API, replicated message cluster, processing workers, 3-node database, read API/dashboard, synthetic generator and monitoring. The selected tools must fit local resources and the exam's explicit replication/fault-test requirements.
