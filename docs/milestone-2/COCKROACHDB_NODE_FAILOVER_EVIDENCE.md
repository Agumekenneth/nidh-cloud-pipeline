# M2 — CockroachDB node-1 graceful-stop database-availability test

**Evidence:** Student-provided terminal transcript, 21 November 2026.  
**System:** CockroachDB v26.2.12, 3 Docker nodes, synthetic-only `nidh_m2_test`; three voting replicas previously verified for test range 83.

## Procedure and observations

Student pulled `test_node_failover.sql` and then ran `docker compose stop roach1`, receiving a successful container-stopped response.

With **roach1 offline**, student executed `test_node_failover.sql` over SQL connection `roach2:26257`:

| Check | Measured output | Interpretation |
|---|---:|---|
| Existing canonical vaccination accessible | 1 | Existing test record readable with one node down |
| Existing receipts accessible | 2 | Previously committed receipt rows readable |
| New dose insert | `INSERT 0 1` | New synthetic vaccination accepted |
| New receipt insert | `INSERT 0 1` | New synthetic receipt accepted |
| Transaction `COMMIT` | Success | Atomic two-table transaction completed with node 1 offline |
| New vaccination query | 1 | Committed new record readable |
| New receipt query | 1 | Committed receipt readable |
| Reported data range | 83 | Test table still mapped to range 83 |
| Range configuration | replicas `{1,2,3}`; voting replicas `{1,3,2}` | **Configured** three voting replicas. These arrays do not imply all three nodes were live during outage |
| Range leaseholder | **2** | Lease transferred away from stopped node 1 |

**Availability verdict:** **PASS** for one *gracefully stopped* database node: a two-of-three surviving majority served reads and committed a new transaction. This is a local single-container test, not AZ/site resilience. The test did not measure recovery latency or publish through the whole NIDH pipeline, and is not the Annex C repeated hard-kill requirement.

## Restart status — not yet verified

Student next ran `docker compose start roach1`, and Docker reported `Started`. An **immediate** `cockroach node status` from roach2 showed:

| Node | is_available | is_live |
|---|---|---|
| 1 (roach1) | **false** | **false** |
| 2 (roach2) | true | true |
| 3 (roach3) | true | true |

The student then displayed the last 40 lines of `roach1` logs, showing earlier graceful shutdown completion followed by the new process's insecure-mode and deprecated SQL/RPC listener warnings. The excerpt did **not** show completion of restart/rejoin.

**Recovery verdict: PENDING.** A successful `docker compose start` does not prove that CockroachDB node 1 is live, its leaseholders recover normally or its range replicas catch up. Wait for startup and inspect the current state before any further fault injection.

### Required follow-up (from `experiments/m2-cockroachdb`)

```bash
docker compose ps -a
docker compose exec roach2 ./cockroach node status --insecure --host=roach2:26257
docker compose exec -T roach2 ./cockroach sql --insecure --host=roach2:26257 <<'SQL'
SELECT
  (SELECT count(*) FROM nidh_m2_test.public.vaccinations_m2
   WHERE child_id='SYN-CHILD-NODE1-DOWN') AS outage_doses,
  (SELECT count(*) FROM nidh_m2_test.public.submission_receipts_m2
   WHERE record_id='00000000-0000-4000-8000-000000000401') AS outage_receipts;
SELECT range_id, replicas, voting_replicas, lease_holder
FROM [SHOW RANGES FROM TABLE nidh_m2_test.public.vaccinations_m2 WITH DETAILS];
SQL
```

If roach1 is still not live, capture `docker compose logs --tail=100 roach1` and do **not** stop another replica or wipe volumes. After node recovery, confirm actual Raft replica state/catch-up separately before claiming full post-failure replica recovery.

## Further M2/M3 evidence still required

- New `roach1` process rejoined and `is_available=true, is_live=true`.
- Range replica catch-up verified, not just configured replica IDs.
- One hard kill of a DB node, timed recovery, eventual application-level transaction retry handling.
- 100 concurrent edits and duplicate-dose races; message consumption, ACK/DB reconciliation and 20 D1 broker/handler kills with the full pipeline.
- Local insecure mode is not production-compliant; implement TLS/RBAC plan and synthetic-only data discipline.

Reference: CockroachDB node status, https://www.cockroachlabs.com/docs/stable/cockroach-node; CockroachDB range replication, https://www.cockroachlabs.com/docs/stable/architecture/replication-layer.html.
