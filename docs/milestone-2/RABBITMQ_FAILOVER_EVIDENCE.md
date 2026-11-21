# Milestone 2 — RabbitMQ graceful leader-stop failover evidence

**Observation date:** 21 November 2026.  
**Evidence:** Student's terminal transcript from `experiments/m2-rabbitmq` (provided in conversation; uploaded as `Pasted text(20261121-185635).txt`).  
**Scope:** One **graceful** stop/restart of the `rmq1` container. Does **not** prove abrupt kill, publisher availability during the outage, exact record-ID preservation, end-to-end database persistence, or Annex C 20-run tests.

## Pre-failure state

The queue-depth check on `rmq1` returned:

| Quorum queue | Ready | Unacknowledged |
|---|---:|---:|
| `nidh.vaccination.p0` | 23 | 0 |
| `nidh.vaccination.p1` | 20 | 0 |
| `nidh.vaccination.p2` | 18 | 0 |
| **Total** | **61** | **0** |

60 of these messages were submitted in the successful 60/60 publisher-confirm smoke test; one additional message was present from an earlier test. The earlier event has not independently been inspected, so its origin is a plausible inference, not confirmed fact.

## Controlled failure

Student ran `docker compose stop rmq1`; Docker reported `nidh-m2-rabbitmq-rmq1-1 Stopped`. From `rmq2`, while `rmq1` was stopped, `rabbitmqctl list_queues` reported **exactly the same** ready/unacknowledged counts for all three queues.

`rabbitmq-queues quorum_status` recorded:

| Queue | rmq1 | Surviving leader | Surviving follower | Both survivor voters | Last log/written/applied/commit index on both |
|---|---|---|---|---|---|
| `p0` | `noconnection` | `rabbit@rmq2` | `rabbit@rmq3` | Yes | All 30, term 3 |
| `p1` | `noconnection` | `rabbit@rmq2` | `rabbit@rmq3` | Yes | All 25, term 2 |
| `p2` | `noconnection` | `rabbit@rmq3` | `rabbit@rmq2` | Yes | All 23, term 3 |

**Finding:** All three partitions retained a live **two-of-three voting majority** and elected leaders among the survivors. Counts of 61 ready, zero unacknowledged remained accessible through `rmq2`. Initial leaders of all three queues had been on `rmq1`, so this test exercised leader-election behavior rather than only stopping an idle follower.

## Restart and verification still required

Student ran `docker compose start rmq1`. Docker returned `Started`; immediately afterward `docker compose ps` showed `rmq1 Up Less than a second (health: starting)`, while `rmq2` and `rmq3` were healthy.

**Do not mark recovered cluster healthy yet.** Next collect:
```bash
docker compose ps
docker compose exec rmq1 rabbitmqctl cluster_status
docker compose exec rmq2 rabbitmqctl list_queues name messages_ready messages_unacknowledged
for i in 0 1 2; do
  docker compose exec rmq2 rabbitmq-queues quorum_status --vhost / "nidh.vaccination.p${i}"
done
```
Confirm all three nodes healthy/reconnected and each queue lists three online voters with log catch-up. Do not delete queues or volumes.

## Acceptance decision

- [x] Previously ACKed messages remained **counted and accessible** in queue statistics during graceful `rmq1` stop (61 ready).
- [x] All three partitions elected a surviving leader with majority voters.
- [x] Docker accepted restart command for `rmq1`.
- [ ] `rmq1` healthy again with a three-member cluster and full queue replica rejoin after restart.
- [ ] Verify **exact UUID/payload identity** of 60 confirmed messages (the JSON local evidence was excluded from Git).
- [ ] Verify **new** publisher confirms during two-node operation and reconnecting clients (the earlier test did not publish during outage).
- [ ] Abrupt SIGKILL or equivalent under Annex C conditions; repeat 20 D1 tests, add DB reconciliation and timing.
- [ ] Test full three-node DB/combined stack memory under realistic workload.

**Conclusion:** **PASS for a three-quorum-queue graceful leader-stop and two-of-three survival test**. **Partial for overall M2 broker-fault validation.**

Reference: RabbitMQ official Quorum Queues documentation, https://www.rabbitmq.com/docs/quorum-queues — Raft leader election, majority availability and joining follower log replication.
