# Milestone 2 — CockroachDB recovery following a graceful single-node outage

**Evidence date:** November 21, 2026. **Source:** Student-supplied local terminal transcript. **Environment:** Three-node CockroachDB v26.2.12 local Docker Compose cluster, synthetic test data.

## Observed recovery

After `docker compose stop roach1` and a successful read/write test via `roach2`, the student restarted `roach1`. The first node-status check immediately after restart had temporarily shown node 1 unavailable. A subsequent check gave:

| Node | Available | Live |
|---|---|---|
| `roach1` | true | true |
| `roach2` | true | true |
| `roach3` | true | true |

The container list also showed all three database containers running. The `roach1` startup log confirmed `status: restarted pre-existing node`, `nodeID: 1`, and the same cluster identifier.

## Durable records after recovery

| Query | Student-observed value |
|---|---:|
| Vaccination committed while node 1 was stopped | 1 |
| Submission receipt committed while node 1 was stopped | 1 |
| Table range ID | 83 |
| Reported replica IDs | `{1,2,3}` |
| Reported voting replica IDs | `{1,3,2}` |
| Leaseholder | Node 2 |

**Result:** Initial graceful single-node failure and recovery test passed: the surviving nodes committed a transaction and the new records remained readable after the stopped node rejoined. Replication topology was reported across nodes 1–3.

**Scope limits:** This was one local Docker-container graceful stop, not a hard kill, an availability-zone failure, or an end-to-end NIDH pipeline recovery. Actual per-replica log catch-up was not separately measured. No measured full workload, production security configuration, or 20-run acknowledged-durability test is claimed.

**Security:** The experimental CockroachDB nodes use `--insecure`, only for wholly synthetic local tests. Production requires security controls.
