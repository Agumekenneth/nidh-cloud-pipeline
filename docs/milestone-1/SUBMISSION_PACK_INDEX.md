# M1 architecture/resilience design pack — draft index and approval checklist

**Exam:** UCU DSC3219 Advent 2026, M1 (20 marks). **Status: working drafts created, not examiner-ready; student review and actual page-layout/export checks still required.** All numerical figures must be marked Given (from paper), Calculated or Assumed. The current prototype environment is local MacBook + Docker Compose; the *production* diagram shows an independently deployed three-zone design, not tested production infrastructure.

## Required mark-bearing elements

| Required item | Mark(s) | Draft file(s) | Review gate |
|---|---:|---|---|
| End-to-end logical flow | 7 | [01-dataflow](diagrams/01-end-to-end-dataflow.drawio) | Inspect source → durable publish/confirm → process → DB → audited reads, exception paths |
| Nodes, zones, replication | 6 | [02-production](diagrams/02-production-deployment.drawio), [02b-local](diagrams/02b-local-prototype.drawio) | Clearly distinguish physical AZs from shared-Mac containers; actual broker/DB technology remains provisional |
| Five pilot failures; two drawings | 3 | [failure matrix](FAILURE_AND_TEST_MAP.md), [03-partition](diagrams/03-network-partition-failure.drawio), [04-overload](diagrams/04-overload-failure.drawio) | Detect/tolerate/recover/verify; ensure each diagram has readable labels |
| Data model | 2 | [one-page candidate](DATA_MODEL_ONE_PAGE.md) | Confirm Annex B schema, deterministic idempotency and logical dose integrity; **render and check <=1 page** |
| Capacity with workings | 1 | [one-page candidate](CAPACITY_ONE_PAGE.md) | Verify national-rate arithmetic and explicitly assumed overhead/horizon; **render and check <=1 page** |
| Exact ACK and disaster recovery | 1 | [ACK and DR](ACKNOWLEDGEMENT_AND_DR_SUMMARY.md) | Confirm precise durability boundary, single-fault RPO/RTO and separate region DR targets |
| Supporting technical justification | No standalone marks | [justification draft](TECHNICAL_JUSTIFICATION_DRAFT.md), [availability worksheet](AVAILABILITY_AND_DR_WORKSHEET.md) | **Render technical justification within <=4 pages**, checking source claims and IEEE citation order |

## Critical open decisions before a submission

- [ ] Verify MQTT/SMS mock semantics, true durable broker-confirmation setting and correct partial-batch treatment; preserve ACK UUID → stored/outcome reconciliation.
- [ ] Complete M2 selection and make the exact broker/DB replica and consistency/transaction claims technology-specific. Do not label CouchDB as Raft or assume SQL transactions in CouchDB.
- [ ] Review the **physical production** diagram's 3-zone failover paths (the local MacBook has no physical host high availability).
- [ ] Confirm operational reconciliation of **acknowledged UUIDs vs dose rows** when multiple submissions target one logical dose; document separate persisted receipt/outcome states.
- [ ] Check actual printed page counts, proofread figure labels, export diagrams as legible PDFs/PNGs, and ensure drawing IDs render in diagrams.net.
- [ ] Verify **all IEEE references and final numbered order**, including vendor versions and Ugandan legal source. Source footnotes may require simplification during page layout.
- [ ] Reconcile the experimental M4 scale k (candidate 20) separately from M1 **national** capacity calculations.
- [ ] Check the actual Moodle Day 1/Day 3 deadline and submit by the official EAT time.
- [ ] Include the examination's required submission integrity declarations **when preparing the formal submission**, rather than inserting boilerplate into each working document.

**No claim of completed performance testing or achieved availability is made by these drafts.**

## Compiled PDF review package — 21 November 2026

**[Complete 14-page review PDF](NIDH_M1_Complete_Review_Package.pdf)** — committed to the `agume` branch as a GitHub binary file; use this exact PDF for the current review snapshot.

The conversation-generated review package has **14 pages**: a **10-page design pack** (cover, five printable vector diagrams, five-failure matrix, one-page data model, one-page capacity estimate, ACK/DR summary) and a **separate four-page technical justification**. The **complete review PDF is now committed to GitHub**; other separate PDF exports remain chat-delivered only. The print-oriented vector diagrams are faithful companion redrafts, not identical exports from the editable .drawio XML source.

**Outstanding approval gates:** student checks graphic fidelity to the .drawio diagrams, specific selected broker/database consistency and replication semantics, the exact Annex C reconciliation treatment of acknowledged UUIDs and canonical dose conflicts, official Day 1/Day 3 dates, final IEEE bibliography and source support, and the course-required per-submission declaration before submission. No infrastructure testing, replication reliability or measured uptime is claimed.
