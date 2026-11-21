# Milestone 1 — Editable architecture drawings

**Five editable diagrams have been drafted and their XML cell IDs and references checked.** They are ready for student visual review and PDF/PNG export, but the selected technologies, final technical claims, and layout at print scale remain **provisional**; none is approved or submitted examination output. Open the .drawio files in [diagrams.net](https://app.diagrams.net/) using **File → Open From → Device** after downloading them, or use the desktop app. Keep the .drawio editable sources and export PDFs/PNGs only once the examiner-ready diagrams and labels have been reviewed.

| File | Focus | Exam marks |
|---|---|---|
| [01-end-to-end-dataflow.drawio](01-end-to-end-dataflow.drawio) | Offline tablet, mock SMS/USSD, isolated sensor/vaccination streams, broker ACK point, processor, DB, read paths, alerts | M1(a), 7 |
| [02-production-deployment.drawio](02-production-deployment.drawio) | **Primary M1(b):** production placement across three independent Availability Zones, broker and DB replicas, API/worker distribution, quorum notes, DR design target | M1(b), 6 |
| [02b-local-prototype.drawio](02b-local-prototype.drawio) | **Supporting M1(b):** MacBook/Docker Compose implementation with three broker and three DB containers sharing a single physical host; explicitly limited fault domain | Companion to M1(b) |
| [03-network-partition-failure.drawio](03-network-partition-failure.drawio) | Pilot failure 2: **detect → tolerate → recover → verify**, including minority/majority quorum behavior and clock skew | M1(c), part of 3 |
| [04-overload-failure.drawio](04-overload-failure.drawio) | Pilot failure 3: **detect → tolerate → recover → verify**, including retry jitter, independent sensor traffic and backlog draining | M1(c), part of 3 |

## Verify these technical details before submitting

- The **production drawing** describes broker and database replicas across three separate Availability Zones, while the new [local prototype drawing](02b-local-prototype.drawio) shows **three broker containers and three database containers sharing the MacBook**. The prototype does *not* prove physical-host or AZ resilience; the production diagram remains a design proposal. See ADR-003.
- Broker candidates (RabbitMQ Super Streams, Kafka, Redpanda) and database candidates (CouchDB, CockroachDB, Cassandra) remain **provisional** until compared and approved in Milestone 2. Do not confuse replication factor with the number of logical partitions.
- Successful ingestion ACK must follow confirmed durability for *every accepted record*. The actual broker's ISR/quorum and API batch failure paths require demonstration. Kafka exactly-once producer options do *not* provide end-to-end exactly-once DB writes.
- Database replication should be explained at the **range/consensus group** level, not merely as a picture of three containers. CockroachDB range replicas are dynamic; a sketch with DB1/DB2/DB3 does not prove every range has three voters.
- Part A's regional outage target (RPO <=5 min and RTO <=4 h) is **design-only**; specify an actual cross-region recovery scheme before the final pack.
- All five diagrams now have editable source files; **final rendering and printed-label readability still require review**. The full M1 design also needs a coherent <=1-page data model, <=1-page capacity calculation, explicit mathematical ingestion availability estimate, <=4-page written justification with IEEE citations, and a complete five-failure table.
- Annotated failure sketches complement, but do not replace, the five-row **detect/tolerate/recover/verify** failure table.
- For exported submissions, ensure connectors and small text remain legible. Final examiner submissions should cite underlying sources in IEEE form and disclose significant AI assistance.

## Independent student review

- [ ] Confirm these diagrams match the paper, Part A, Part B M1, and Annexes A–C.
- [ ] Review correctness of API ACK, redelivery, shard selection, and replication semantics.
- [ ] Check selected-source references and legal/privacy boundaries.
- [ ] Edit for actual technologies and faults on the selected deployment.
- [ ] Approve final diagrams for inclusion in the student's own submission.

**Provenance:** First diagram XML drafts generated with ChatGPT assistance on 2026-11-20; revision and acceptance must be performed and logged by the student (see `docs/ai-use/DECLARATION_TEMPLATE.md`).
