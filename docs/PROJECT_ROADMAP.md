# DSC3219 — project roadmap (working plan)

> STATUS: Planning scaffold, not an examination submission. Based on the UCU Advent 2026 DSC3219 examination paper, Parts A–C and Annexes A–C. Day 1 is the actual Moodle release date, **not** a calendar date inferred from this repository.

## Project objective
Design, justify, implement, measure, and defend a reliable National Immunisation Data Hub (NIDH) pipeline for **wholly synthetic** vaccination and fridge-temperature records.

## Timeline and evidence gates

| Stage | Deadline (EAT) | Deliverable / evidence gate | Marks |
|---|---|---|---:|
| M1: Architecture and resilience | Day 3 | Data-flow (7), deployment (6), five-failure table plus two annotations (3), <=1-page data model (2), <=1-page working capacity calculation (1), acknowledgement/DR (1); <=4-page supporting justification | 20 |
| M2: Tool selection | Day 4 | <=6-page selection report: stack (3), 4–6 comparisons including datastore (7), traceability (3), USD 8,000/mo cost model (4), privacy (3), updated named architecture | 20 |
| M3: Reproducible prototype | Day 7 | Components (7), README + one-command start (4), CONTRIBUTIONS.md (2), THIRD_PARTY.md (2), <=5-minute video (5); freeze tag `m3-prototype` | 20 |
| M4: Experiments & supervised session | Days 8–9 session; Day 11 log | E1–E6 (10), measured scaling and remeasured optimisation (5), supervised cold-start/fault/reconciliation (5) | 20 |
| M5: Report & defense | Day 13 report; Day 14 panel | Final report (10), 12-minute technical presentation (5), ~6-minute individual questioning (5) | 20 |
| Post-panel cleanup | Within seven days after panel | Delete synthetic datasets, DB volumes, containers and cloud resources; signed declaration | Mandatory |

Day 2 Moodle registration; Day 10 reserved contingency session. Confirm actual dates/slots on Moodle before planning any late work.

## Dependency map

```mermaid
flowchart LR
  R[Exam requirements] --> M1[M1 Architecture]
  M1 --> M2[M2 Tool selection]
  M2 --> M3[M3 Reproducible prototype]
  M3 --> M4[M4 E1–E6 and fault evidence]
  M4 --> M5[M5 Report and defense]
  M5 --> CL[Secure deletion]
  R -.-> E[AI-use, source, third-party and evidence registers]
  E -.-> M1
  E -.-> M2
  E -.-> M3
  E -.-> M4
  E -.-> M5
```

## Operating discipline

1. Trace each design decision to the exam and a method of verification.
2. Label every numerical value **Measured**, **Calculated**, or **Assumed**.
3. Keep raw commands, run dates, machine specs, sent/acknowledged logs, and reconciliation evidence.
4. Cite external technical claims using verified IEEE references; do **not** cite AI as authority.
5. Declare significant AI assistance in **each milestone submission**. Student must verify, understand, and own all analysis and conclusions.
6. Never use real patient, caregiver, phone, facility or Ministry data; mock SMS only.
7. Never claim RPO=0, uptime, latency, failover, or cost without a matching design calculation or test.
8. No AI tools during the supervised session or panel questioning.

## Current hosting decision — 2026-11-20

The student has **revised the primary prototype deployment to local MacBook + Docker Compose**, subject to a measured hardware/cluster feasibility gate. See [ADR-003](decisions/ADR-003-local-examination-hosting.md) and [LOCAL_EXECUTION_PLAN](milestone-3/LOCAL_EXECUTION_PLAN.md). [ADR-001](decisions/ADR-001-prototype-hosting.md) and the AWS execution plan are retained as superseded decision history. The local host has a reported dual-core i7 and 16 GB RAM, below Annex A's standard 4-CPU-core machine specification; Annex A explicitly permits lighter equivalents/scale divisor changes for smaller hardware, but still requires 3 database nodes, replicated broker nodes and 3 logical partitions. **Start with k=20 as a proposal**, measure resources before finalizing. The production architecture continues to show AZ/region resilience as *design only*, not a local test claim. Database/broker selections remain open for M2.

## First approval gate
- [ ] Student verifies this roadmap against Moodle deadline announcements.
- [ ] M1 requirements traced (see `milestone-1/REQUIREMENTS_MATRIX.md`).
- [ ] Architecture alternatives and failure modes reviewed (do not treat drafts as final decisions).
- [ ] Sources and limitations checked in `references/REFERENCE_REGISTER.md`.
