# Milestone 2 — Abrupt RabbitMQ broker SIGKILL test

**Evidence:** Student-supplied terminal log `Pasted text(20261121-191837).txt`, 21 November 2026.  
**Test scope:** One abruptly terminated RabbitMQ broker container, `docker compose kill -s SIGKILL rmq2`, on the existing three-broker, three-quorum-partition local test cluster. A single node failure was tested, **not** total-host power failure, loss of two voting replicas, nor Annex C's 20-run kill protocol.

## Starting state and failure

- Image: RabbitMQ 4.3.8 on three containers; `rmq2` healthy before test.
- `rmq2` was the last-observed leader of partition 0 and partition 1, while `rmq3` led partition 2.
- Docker confirmed `nidh-m2-rabbitmq-rmq2-1 Killed`.
- While `rmq2` was disconnected, `rabbitmqctl list_queues` from `rmq1` showed exactly **61 ready messages**, **0 unacknowledged**:

| Partition | Ready during failure | Unacknowledged |
|---|---:|---:|
| `p0` | 23 | 0 |
| `p1` | 20 | 0 |
| `p2` | 18 | 0 |
| **Total** | **61** | **0** |

## Quorum leader-election result during SIGKILL

| Partition | Current leader | Current follower | Unavailable replica | Raft committed/log indices at survivors |
|---|---|---|---|---|
| `p0` | `rmq1` | `rmq3` | `rmq2: noconnection` | Both 78, term 4 |
| `p1` | `rmq1` | `rmq3` | `rmq2: noconnection` | Both 67, term 3 |
| `p2` | `rmq3` | `rmq1` | `rmq2: noconnection` | Both 60, term 3 |

**Interpretation:** the two surviving replicas in each queue retained voting majority, had an elected leader, and agreed on the reported Raft state. A successful list-queues command and quorum inspection demonstrate availability of the queue metadata and preserved counts. This test did **not** attempt new publishes with `rmq2` down or measure failover time.

## UUID-level verification after starting rmq2

Student ran `docker compose start rmq2`; Docker responded `Started`. The immediately following Compose status still showed `rmq2: health: starting`; `rabbitmqctl cluster_status` at that moment listed only `rmq1` and `rmq3` as **Running Nodes**, although `rmq2` appeared among Disk Nodes.

Next, `python verify_record_ids.py` reported:

- Source baseline: **60** unique confirmed UUIDs
- Inspected and requeued: **23** (`p0`), **20** (`p1`), **18** (`p2`)
- **0 missing** confirmed UUIDs; **0 duplicate** UUIDs
- **1** extra earlier-test UUID, consistent with prior false-negative publisher script
- Queue depths restored: **True**, p0=23, p1=20, p2=18
- Script exit: **PASS**

**Important labeling caveat:** script printed `PASS: ... after graceful failover` and wrote `post_failover_uuid_verification.json` because the existing utility has a hard-coded scenario name and output filename. This run definitely used `SIGKILL`; the script's wording is not reliable for distinguishing failure type. The existing local JSON output may have overwritten an earlier output; preserve the attached terminal log separately.

## Verdict

**PASS:** One SIGKILL of previously healthy `rmq2` was tolerated by all three logical quorum partitions with two-of-three voting replicas; all 60 previously confirmed UUIDs were present exactly once in the subsequent non-destructive fetch-and-requeue verification.

**Pending:** Verify that `rmq2` eventually becomes **healthy and running** again and rejoins as a **third live voting replica in each partition**. Also check no alarms or network partitions. Only then mark *three-node cluster recovery* fully passed.

**Not yet tested:** new publisher confirms *during* outage, concurrent publish/kill boundary, message latency, consumer acknowledgements, database writes, host-level resilience, and the **20-run Annex C acknowledged-durability** acceptance test. Avoid claiming these results as fully proven.

## Required post-restart check (run from experiment directory)

```bash
docker compose ps
docker compose exec rmq1 rabbitmqctl cluster_status
for i in 0 1 2; do
  docker compose exec rmq1 rabbitmq-queues quorum_status --vhost / "nidh.vaccination.p${i}"
done
```

Verify all three brokers healthy; `Running Nodes` includes rmq1, rmq2 and rmq3; three online voters in each queue, logs caught up. No volume deletion is required.

**Technical source:** RabbitMQ, “Quorum Queues,” https://www.rabbitmq.com/docs/quorum-queues.
