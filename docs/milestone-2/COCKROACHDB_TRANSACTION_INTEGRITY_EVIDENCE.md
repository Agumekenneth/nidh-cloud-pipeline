# M2 CockroachDB sequential vaccination transaction integrity — measured result

**Test date:** 21 November 2026. **Source:** student terminal output from `docker compose exec -T roach1 ./cockroach sql --insecure --host=roach1:26257 < test_vaccination_integrity.sql`. CockroachDB v26.2.12, local three-node test cluster, synthetic data only. This file reports results observed in the supplied console; it does not claim independent access to the running database.

| Integrity assertion | Actual result | Outcome |
|---|---:|---|
| Canonical dose rows for `SYN-CHILD-M2-001` | **1** | PASS |
| Distinct tested submission receipts | **2** | PASS |
| Accepted receipt | **1** | PASS |
| Duplicate receipt | **1** | PASS |
| Rows for rolled-back child | **0** | PASS |
| Rolled-back receipt rows | **0** | PASS |

**Observed SQL events:** `CREATE DATABASE`, `CREATE TABLE` for two tables; first transaction inserted dose and receipt and `COMMIT` succeeded; second conflicting logical-dose insertion returned `INSERT 0 0` while a distinct receipt insertion returned `INSERT 0 1` and committed; an exact same-`record_id` receipt retry returned `INSERT 0 0`; a deliberate two-table transaction returned `ROLLBACK` and left zero matching rows.

CockroachDB printed a schema-change notice: `waiting for job(s) to complete`. The later `CREATE TABLE`, DML and SELECT statements all succeeded.

## Actual range placement

Both tested tables' `SHOW RANGES ... WITH DETAILS` query results:

| Field | Value |
|---|---|
| Range ID | **83** |
| Replicas | `{1,2,3}` |
| Voting replicas | `{1,3,2}` |
| Leaseholder | `1` |

Both tables were found in **the same range 83** at test time. This is three voter replicas of that range, **not two independent replication groups**.

## Limits and next validation

- The `UNIQUE(child_id,vaccine_code,dose_no)` constraint prevented a second *sequential* canonical dose while allowing separate `record_id` receipts.
- **The test script manually labels the second receipt `duplicate` and hard-codes the first dose UUID as the canonical reference.** This does **not** prove real application-level duplicate classification. The worker must derive the winning dose and outcome reliably, including when two requests race.
- Single-process sequential transactions and explicit rollback do **not** demonstrate 100 concurrent edits, automated serialization retries, exactly-once end-to-end processing or resilience to database node loss.
- An isolated three-node local Docker cluster is not a multi-AZ deployment.
- **Next controlled gate:** stop the range-83 leaseholding node `roach1` *gracefully*, verify reads plus a fresh durable transaction through `roach2`, restore `roach1`, then confirm rejoined replicas. Do not call this test the exam's 20-run SIGKILL and reconciliation experiment.

References: [CockroachDB developer/transaction basics](https://www.cockroachlabs.com/docs/stable/developer-basics.html), [Range replication](https://www.cockroachlabs.com/glossary/distributed-db/range-replication/).
