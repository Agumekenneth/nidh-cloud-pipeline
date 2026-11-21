# M1(f) — Exact ACK Point and Disaster-Recovery Summary

**Status:** Proposed architecture contract; not an observed implementation. **Exam authority:** Part A, M1 and Annex C [1].

## Acknowledgement point — where RPO=0 begins

**Exact trigger:** The ingestion API returns **HTTP 2xx success for a batch only after every record in that accepted batch has received a verified durable publisher confirmation from the configured replicated vaccination stream**. The confirmation must represent persistence to the required replica quorum, **not** API memory, an unreplicated queue, or merely a socket write [3]. The API validates authentication, envelope/schema, UUID structure and batch limits **before** publishing.

- **If all required confirmations arrive:** return success containing the precise accepted `record_id` set; append these UUIDs to the client's ACK log as Annex C requires.
- **If a confirmation fails, times out or its outcome is uncertain:** do **not** return all-success. Return a retryable non-success (or an explicitly specified per-record receipt contract) and retry with **unchanged client UUIDs** and exponential backoff/jitter. Partial publication can already have happened, so the processor must be idempotent; a batch retry is not an exactly-once guarantee.
- **After ACK:** a separate at-least-once worker validates semantic rules, writes canonical vaccinations and durable submission outcomes into the distributed database, records conflicts/rejections, and advances consumer position only when handling is durably complete. Annex C reconciles **after broker lag is zero**. The acknowledged-to-DB outcome invariant must hold even if the worker crashes; **this has not been demonstrated yet**.
- **Explicit unresolved correctness issue:** if a previously acknowledged, structurally valid UUID is later determined to be a logical duplicate/conflict, the system must preserve a durable receipt/outcome in DB *without* materialising another logical-dose row. We must specify and verify the exact examiner reconciliation queries and batch response policy before M3; generic broker publisher confirmation alone cannot prove end-to-end zero-loss or zero-duplicate results.

## Recovery targets and mechanisms

| Failure scope | **Given** target | **Proposed** recovery mechanism and evidence |
|---|---|---|
| One broker/DB node or one production AZ | **RPO=0 on acknowledged records; RTO≤30 min** | Put three replicas in independent zones and require correct quorum confirmation before success; detect health/lag/disk alarms, route through majority, replace failed member, rebuild replica, drain backlog and recheck ACK/DB IDs. Use F1/F2/F5/D1 to test **logical containers**; measure total recovery time. |
| Planned maintenance | Keep 24-hour clinic ingress available | Preflight quorum health, restart/upgrade one member at a time, wait for replication catch-up, audit failed requests and ACK outcomes; demonstrate E5. |
| Whole region/site | **Design only: RPO≤5 min; RTO≤4 h** | Ship a continuous replicated event journal to an independent secondary region, checkpoint replication lag at **<5 min** with alerts; use periodic snapshots for faster restore and a rehearsable failover runbook for API, consumers, DB, IAM, cache and DNS. **Backups alone without bounded change-log lag cannot justify five-minute RPO.** |

**Design-only availability targets:** ingestion 99.95%, dashboard/API 99.9%. See [availability worksheet](AVAILABILITY_AND_DR_WORKSHEET.md) for mathematical **Assumed/Calculated** model and limitations; do not claim the local MacBook offers multi-AZ service availability.

**Sources:** [1] examiner requirements; [2] Raft consensus; [3] RabbitMQ stream replication and publisher confirmation; [4] AWS physically separate AZs. Underlying technology and exact durability configuration remain subject to M2 approval.
