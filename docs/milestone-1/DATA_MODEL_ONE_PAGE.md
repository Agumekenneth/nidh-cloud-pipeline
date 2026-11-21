# M1(d) — NIDH Data Model (one-page draft)

**Source:** DSC3219 exam, Part A and Annex B/C [1]. **Given** fields are distinguished from **Proposed** fields and rules. All records and identities are synthetic.

| Data entity / key | Fields (Given unless marked *Proposed*) | Integrity and processing rule (Proposed) |
|---|---|---|
| **Vaccination** | `record_id` UUIDv4; `child_id` SYN- + 10 digits; `facility_id` F0001–F3200; `district_id` D001–D150; `vaccine_code` {BCG, OPV, PENTA, PCV, ROTA, IPV, MCV}; `dose_no` 1–3; `batch_no`, `device_id`, `administered_at`, `device_ts`; payload padded to ~1 KB | `record_id` uniquely identifies one submission. **At most one active vaccination** per logical key `(child_id, vaccine_code, dose_no)`. No silent overwrite of conflicts. |
| **Receipt / idempotency ledger*** | `record_id`, `batch_id`, `received_at`, `commit_status`, `logical_dose_key`, `server_ts` | Durable mapping of every *successfully acknowledged* UUID to a final DB outcome. Client retries a UUID without creating an extra dose; receipts and dose rows have **separate reconciliation queries**. |
| **Revision / conflict log*** | `conflict_id`, `record_id`, `logical_dose_key`, `base_version`, `new_version`, `server_ts`, `decision`, `payload_hash` | Append-only evidence of conflicting edits. Conditional version checks prevent silent lost updates; deterministic policy must be fixed in M2/M3 and proved for 100 concurrent edits. |
| **Sensor reading** | `sensor_id`, `facility_id`, `ts`, `temp_c` (~120 B) | Unique logical sensor event key: `(sensor_id, ts)`*, with validated time and temperature. |
| **Reject / DLQ*** | `rejection_id`, `record_id`, `reason`, `created_at`, `payload_hash` | Invalid requests return **non-success** before durable intake. Downstream semantic conflicts retain audit and final status; do not silently discard acknowledged UUIDs. |
| **District summary / read audit*** | `district_id`, `vaccine_code`, `period`, `count`, `updated_at`; audit `role`, `scope`, `resource`, `time`, `result` | Incremental coverage views, freshness target ≤60 s; two enforced read roles, district scoping and audited access. |

**Partitioning and consistency (Proposed):** Distribute writes using a high-cardinality stable hashed ID, not district alone; preserve index access for logical-dose uniqueness and district summaries. Require **three verified replicated database nodes** and an explicitly declared consistency/transaction scope. Treat a rejected conflicting *submission* as an audit/receipt, **not** a second vaccination row. For CouchDB, canonical dose-key documents and conditional `_rev` updates would be application logic; for distributed SQL, enforce uniqueness transactionally. Both remain **unselected** pending M2 comparison [5], [7].

**Clock and privacy:** Store `device_ts` unchanged, validate `administered_at` against server time, and record a trusted server timestamp. Expose only role-authorised or public aggregate data. Use mock credentials/SMS and documented TLS and at-rest protection [1], [6].

**Open acceptance gate:** Verify that a broker-confirmed batch's individual `record_id` values all reach auditable DB outcomes after drain; the exact mixed-success/conflict response contract must be demonstrated in M3/Annex C. No performance, durability or data-integrity test has yet been performed.
