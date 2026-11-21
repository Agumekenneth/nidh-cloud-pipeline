# NIDH data model — one-page submission candidate (DRAFT)

> **Not final or approved.** This is an engineering proposal, not an original student conclusion. Distinguish the examiner-prescribed Annex B fields from proposed database design. Condense and format to <=1 page for M1.

## Core entities and integrity constraints

| Entity | Core fields | Proposed consistency/uniqueness | Purpose |
|---|---|---|---|
| Vaccination | `record_id` UUIDv4; `child_id` SYN-##########; `facility_id` F0001–F3200 (scaled); `district_id` D001–D150; `vaccine_code` BCG/OPV/PENTA/PCV/ROTA/IPV/MCV; `dose_no` 1–3; `batch_no`, `device_id`, `administered_at`, `device_ts` | Primary key `record_id`; **logical uniqueness constraint** on `(child_id,vaccine_code,dose_no)` **if** examiner's duplicate definition is taken literally. Resolve conflicting values transactionally; log adjudication evidence. | Durable vaccination history, idempotent retry, explicit conflict control |
| Child revision/conflict | `conflict_id`, `record_id`, `child_id`, `version`, `previous_version`, `submitted_payload_hash`, `decision`, `server_ts` | Unique conflict ID; conditional version/CAS or serializable transaction to avoid lost updates | Audit concurrent edits, deterministic policy for Annex C |
| Sensor reading | `sensor_id`, `facility_id`, `ts`, `temp_c` | Choose composite event key / timestamp+sensor; retention policy | Cold-chain telemetry and alert assessment |
| Reject / DLQ | `rejection_id`, `record_id`, `reason`, `raw_payload_hash`, `received_at` | Append-only by rejection_id; no loss of unexplained poison messages | Document rejected records and failures |
| District aggregate | `district_id`, `vaccine_code`, `period`, `count`, `updated_at` | Cache or pre-aggregated view; refresh <=60 s target | Read isolation / dashboard freshness |
| Read audit | `audit_id`, `role`, `district_scope`, `resource`, `requested_at`, `status` | Append-only audited reads | Evidence for enforced two-role access controls |

## Proposed storage, partitioning and transactional semantics

- **Candidate operational DB:** CockroachDB (not yet selected). Three nodes; document actual replicated-range placement and consistency settings, not just process count.
- **Proposed distribution strategy:** use high-cardinality `record_id` (UUIDv4) for balanced write distribution rather than `district_id` alone; a hot district must not monopolise a shard. Check unique logical-dose index behavior and possible index hotspots in M2/M3.
- **Write semantics:** at-least-once broker delivery, **idempotent** database commits by `record_id`, and an explicit policy for logically duplicate doses with different UUIDs. Avoid last-write-wins on untrusted device clock time.
- **Concurrent edits:** require a deterministic version-based policy selected and tested by the student; save conflict metadata and confirm all 100 outcomes in E6.
- **Clock drift:** preserve `device_ts`, validate client `administered_at` against server policy and record server ingestion time separately; do not silently rewrite timestamps.
- **Security:** synthetic IDs only; role-scoped reads and read audit; encryption in transit/at rest planned. Child-level data never exposed to the public summary dashboard.
- **Annex B:** ~1 KB vaccination payload including padding; ~120-byte sensor event; wholly synthetic values; mock-only SMS.

**Unresolved design issue:** Logical uniqueness on (child_id, vaccine_code, dose_no) can conflict with legitimate correction histories. The student must settle how corrected doses versus different UUID duplicates are represented and justify that against Annex C's logical-duplicate definition.

**Sources:** UCU DSC3219 exam, Annex B and Annex C; additional technical database documentation to be cited in IEEE format once M2 stack is approved.  
**AI-use:** AI-assisted candidate; student review and decision required.
