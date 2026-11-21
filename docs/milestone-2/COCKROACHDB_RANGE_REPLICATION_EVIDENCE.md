# M2 — CockroachDB physical range placement verification

**Evidence:** Student-provided SQL transcript, 21 November 2026, using CockroachDB v26.2.12, a three-node local Docker cluster. This is a **measured result**, not an assumed replication factor.

## Exact SQL result

The student ran `CREATE DATABASE IF NOT EXISTS nidh_m2_test`, created `nidh_m2_test.public.replication_probe`, inserted one wholly synthetic record, and queried:

```sql
SELECT range_id, replicas, voting_replicas, lease_holder
FROM [SHOW RANGES FROM TABLE nidh_m2_test.public.replication_probe WITH DETAILS];
```

The output:

| Metric | Observed |
|---|---|
| Database created | Yes |
| Table created | Yes |
| INSERT | 1 row |
| `SELECT count(*)` | 1 |
| Range ID | **82** |
| Replicas | **{1,2,3}** |
| Voting replicas | **{1,3,2}** (same set; order not meaningful) |
| Leaseholder | **1** |

The query supports that the returned table data range has **three actual voting replicas, each on a separate CockroachDB node**. It does **not** by itself prove no-loss after a node kill, transaction uniqueness, operational AZ separation, correct replication of every table/range in the cluster, throughput, or latency.

## Decision

**PASS:** One genuinely replicated test range was demonstrated, and all three cluster nodes had previously reported `is_available=true` and `is_live=true`. The CockroachDB candidate advances to a SQL uniqueness + atomic transaction test and then controlled single-node failure test.

**Limits:** The three nodes are independent *containers* on one MacBook, not separate availability zones. Source: CockroachDB Range Replication, https://www.cockroachlabs.com/glossary/distributed-db/range-replication/.
