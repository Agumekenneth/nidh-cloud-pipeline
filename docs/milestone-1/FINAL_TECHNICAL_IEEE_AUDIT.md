# Milestone 1 — Technical and IEEE reference review
**Review date:** 21 November 2026  
**Scope:** the 14-page NIDH Milestone 1 *review PDF* and its 4-page technical justification.  
**Decision:** **Technically coherent as a provisional M1 design**, with the explicit conditions below. **Do not claim implemented, empirically reliable, or final technology selection.** Formal submission approval remains with the student and examiner.

## Technical review verdicts

| Topic | Finding | Final wording / verification condition |
|---|---|---|
| National arithmetic | **Checked** | 500,000 / 86,400 = 5.787 records/s; 3,200 × 1,440 = 4,608,000 readings/day = 53.333/s; nominal raw total = 1.05296 GB/day. Linear 5/15/10-min campaign ≈1,100,250 records, consistent with rounded 1.1 million. |
| Workload scaling | **Correctly distinguished** | k=20 is a proposed local test scale, not national production sizing. E3 stays 200 users and the replica counts do not scale down. |
| Multi-zone versus local | **Correct as a design distinction** | Three distinct AWS AZs are a *production design*, not demonstrated by one MacBook with separate containers. |
| RabbitMQ Streams ACK | **Qualified** | Stream publisher confirmation follows replication to the required quorum, **but RabbitMQ Streams do not explicitly fsync each confirmed message**; the docs note OS page-cache risks. Do not say that stream confirmations prove every copy was fsynced. Single-node acknowledged RPO=0 depends on surviving copies, correct topology and 20 D1 trials. Compare quorum queues and their disk flush guarantees in M2. [2] |
| Database replica safety | **Candidate-specific** | CouchDB `q` is shard count and `n` replica count; default `n=3, r=w=2`. This does **not** entail general ACID or serializable transactions. `_view`, `_find` and `_search` read only one replica irrespective of configured read quorum; use direct authoritative document reads for critical conflict decisions. [5] |
| Raft | **Correctly illustrative** | Use Raft's 2-of-3 majority logic only for components that actually implement majority consensus. Do not claim CouchDB's document cluster is a Raft-based DB. [4], [5] |
| ACKed `record_id` vs canonical logical dose | **Open acceptance gate** | Annex C expects zero lost ACK UUIDs in DB **after stream drain**, zero phantoms and zero logical duplicates. A separate submission-receipt table/document is a defensible proposal, but a final query must enumerate every ACKed UUID **and** prove at most one canonical vaccination per (child,vaccine,dose). Persisting a receipt and dose in two non-transactional documents has a recoverable crash window that must be demonstrated before claiming end-to-end correctness. |
| Quorum availability | **Arithmetically correct, hypothetical** | `a=0.995`: `3a²−2a³=0.99992525`. Series product `0.99995×0.99992525×0.9999=0.9997752662` (99.9775%). These parameters are **assumed**; common-cause failures mean the result is *not* a verified annual SLO. |
| CAP/PACELC | **Needs its own source** | Cite Daniel J. Abadi (2012) [7], not solely the Raft paper or CouchDB documentation. Avoid claiming that quorum overlap alone proves linearizable multi-document behavior. |
| Privacy | **Aligned with course paper** | Uganda's Data Protection and Privacy Act (2019) is genuine; use synthetic IDs only and mock SMS; RBAC/audit/TLS and encryption-at-rest are *design/implementation requirements*, not evidence already implemented. [1], [6] |
| Disaster recovery | **Design only** | Regional RPO≤5 min needs bounded independent journal-copy lag and runbook; region RTO≤4 hours requires restoration and catch-up plan, not just a backup statement. |
| Figures and page counts | **Checked as review artefacts** | Five vector companion figures + five-failure table, one-page data model, one-page capacity sheet, ACK/DR summary and a four-page justification. Companion figures are not identical exports from .drawio files; verify final fidelity before submission. |

## Corrected IEEE-style source list, in existing PDF citation order

[1] Uganda Christian University, “DSC3219 Cloud and Distributed Systems: Advent 2026 Examination,” Parts A–C and Annexes A–C, course examination paper, 2026.

[2] RabbitMQ, “Streams and Superstreams (Partitioned Streams),” *RabbitMQ Documentation*. [Online]. Available: https://www.rabbitmq.com/docs/streams. [Accessed: Nov. 21, 2026].

[3] Amazon Web Services, “Regions and Zones,” *Amazon EC2 User Guide*. [Online]. Available: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-regions-availability-zones.html. [Accessed: Nov. 21, 2026].

[4] D. Ongaro and J. Ousterhout, “In search of an understandable consensus algorithm,” in *Proc. 2014 USENIX Annual Technical Conference (USENIX ATC ’14)*, Philadelphia, PA, USA, 2014, pp. 305–319. [Online]. Available: https://www.usenix.org/conference/atc14/technical-sessions/presentation/ongaro.

[5] Apache Software Foundation, “4.4. Shard Management,” *Apache CouchDB 3.5 Documentation*. [Online]. Available: https://docs.couchdb.org/en/stable/cluster/sharding.html. [Accessed: Nov. 21, 2026].

[6] Republic of Uganda, *Data Protection and Privacy Act, 2019*, 2019. Uganda Law Reform Commission online law repository. [Online]. Available: https://publications.ulrc.go.ug/laws-of-uganda/19/acts/218. [Accessed: Nov. 21, 2026].

[7] D. J. Abadi, “Consistency tradeoffs in modern distributed database system design: CAP is only part of the story,” *Computer*, vol. 45, no. 2, pp. 37–42, Feb. 2012, doi: 10.1109/MC.2012.33.

**Reference-number note:** The *current PDF* contains [1]–[6]. To cite PACELC formally, add [7] in its technical section and the reference list, or omit the term. This list is the corrected reference source, **not** proof that the existing PDF binary was edited.

## Pre-submission sign-off boundaries

- [x] Core arithmetic and current primary-source URLs checked.
- [x] Two candidate broker/database consistency caveats identified.
- [x] Draft IEEE metadata and order corrected for [1]–[6], plus PACELC source [7].
- [ ] Student chooses/approves technology-specific claims after M2 comparison.
- [ ] Student finalises receipt/dose reconciliation contract and understands Annex C query.
- [ ] Student updates the *formal* PDF, checks reference citations and examines each figure; current chat PDF is a **review copy**.
- [ ] University-required per-submission AI-use declaration prepared **separately for student approval** (not inserted in this working document).
- [ ] Moodle Day 3 deadline independently verified; no Moodle upload carried out here.
