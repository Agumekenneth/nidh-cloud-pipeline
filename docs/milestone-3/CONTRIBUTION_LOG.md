# Milestone 3 — Individual Contribution and Assistance Log

**Course:** DSC3219 — Cloud and Distributed Systems  
**Project:** National Immunization Data Hub (NIDH)  
**Prepared:** 2026-11-22  
**Status:** Draft for student's factual review; entries below summarize project activities, not independently verified authorship attribution.

| Workstream | Recorded implementation / activity | Evidence | AI assistance to disclose |
|---|---|---|---|
| Infrastructure | Local three-node RabbitMQ and three-node CockroachDB Docker configurations | Live CLI node/cluster checks on 2026-11-22 | Technical guidance, diagnostics, and documentation support |
| Broker topology | Three vaccination quorum queues and separate sensor quorum queue | 3/3 voting online members, one leader each | Design and code assistance |
| Ingestion | FastAPI synthetic vaccination batch endpoint with publisher confirmations | Successful live integration smoke | Code development/refinement and troubleshooting |
| Processing | Vaccination and sensor consumers, SQL persistence and mock alerts | Prior repository smoke-test evidence | Code development/refinement and troubleshooting |
| Integrity | UUID replay handling, canonical dose uniqueness and submission receipts | Live smoke: one canonical dose, two receipts (accepted=1, duplicate=1) | Design and code assistance |
| Read access and monitoring | Role-restricted aggregate reads, dashboard, metrics and snapshot tooling | Earlier documented read/monitoring checks | Code/documentation assistance |
| Synthetic generation and reconciliation | Synthetic JSONL generator, submission event logging, per-run reconciliation | Previously documented 10/10 ACKed UUID reconciliation | Code and testing guidance |
| Testing and verification | Python unit tests, RabbitMQ quorum and database health inspection, application integration smoke | Previously reported 57 passing tests; live status and smoke on 2026-11-22 | Test design, interpretation and troubleshooting |
| Documentation | README, warm-start notes, evidence files, provenance, declaration and demonstration outline | Git repository records | Drafting and editing support |

## Student review and attribution
Before submission, verify each row against the actual Git commit history and your own activities. Identify work materially generated or modified with AI assistance; do not claim unaided authorship of AI-assisted code. Add relevant dates, commit references, manual edits and decisions where the examination's required contribution-log format demands them. This file is a transparent working log, not a signed attestation.

## Scope and limitations
The M3 environment runs entirely on one physical Mac with synthetic data, locally insecure interfaces and mock notifications. The recorded functional tests do not establish results for Milestone 4 E1–E6 load/fault experiments or Annex C D1 durability trials.
