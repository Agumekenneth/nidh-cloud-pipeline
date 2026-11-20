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
