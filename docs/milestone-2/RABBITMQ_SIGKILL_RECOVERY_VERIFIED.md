# M2 — Full RabbitMQ recovery after abrupt rmq2 SIGKILL

**Evidence:** Student terminal output dated 21 November 2026, after the previously recorded SIGKILL test; see `RABBITMQ_SIGKILL_EVIDENCE.md` for the failing-node event and 60/60 UUID verification.

## Recovered cluster — observed

- `docker compose ps`: `rmq1`, `rmq2`, `rmq3` all **healthy**; `rmq2` had been running for 24 minutes since restart.
- `rabbitmqctl cluster_status`: all three under both **Disk Nodes** and **Running Nodes**, RabbitMQ **4.3.8**, Erlang **27.3.4.19**.
- **Alarms:** none; **Network Partitions:** none.
- Summed cluster CPU display **12 virtual core allocations** is not 12 distinct physical cores; all processes are on the student's 4-logical-core MacBook.

| Partition | Leader after recovery | Followers | Voting members | Common Last Log / Written / Applied / Commit index |
|---|---|---|---|---|
| `nidh.vaccination.p0` | `rabbit@rmq1` | `rmq2, rmq3` | 3 | 126 |
| `nidh.vaccination.p1` | `rabbit@rmq1` | `rmq2, rmq3` | 3 | 109 |
| `nidh.vaccination.p2` | `rabbit@rmq3` | `rmq1, rmq2` | 3 | 98 |

All nodes reported `Membership=voter` for all three quorum queues. All replicas reported identical indices within each queue: there is no lag visible in the snapshot. The queue lengths were **not** freshly retrieved in this specific transcript, but immediately preceding SIGKILL validation reported 61 ready messages and exact 60/60 confirmed UUID preservation with no duplicates.

## Verdict

**PASS:** Full broker cluster recovery after one abrupt broker SIGKILL, with all three partitions restored to three connected voting replicas and no observed alarms/partitions. Together with earlier measured results, this supports choosing the **three-partition RabbitMQ quorum-queue design** as the current broker candidate.

**Still not proven:** producing messages *during* a leader outage; concurrent ACK-and-kill boundary; 20 Annex C kill trials; complete API-to-DB reconciliation; throughput and p95 latency; whole-Mac or AZ failure.

**Next M2 gate:** independently evaluate three-node database memory footprint alongside the still-running broker cluster, then verify real CouchDB membership, per-shard replicas, single-node failover, and application-level logical-dose idempotence.
