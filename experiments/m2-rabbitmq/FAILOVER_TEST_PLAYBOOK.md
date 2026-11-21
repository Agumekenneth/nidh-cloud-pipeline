# Controlled RabbitMQ leader-stop feasibility test (M2)

**Precondition:** All three brokers healthy, quorum status shows each queue has 3 voter replicas, publish-confirm smoke test passed 60/60 and there are no other NIDH consumers.

**Scope:** Reversible **graceful node stop**, not SIGKILL, not an AZ or host failure, not Annex C D1's 20 ACK-then-kill tests. Never use `docker compose down -v`, `docker system prune`, `rabbitmqctl purge_queue`, or destructive Docker commands.

**Observed baseline from student test:** queue depths p0=23, p1=20, p2=18, total 61. Do not assume the same counts later if new consumers or publishers are added. The extra p0 record likely came from a prior client assertion bug; its UUID/origin has not independently been examined.

## Run from `experiments/m2-rabbitmq`

```bash
# 1. Confirm normal 3-member status and record the before-state.
docker compose ps
docker compose exec -T rmq1 rabbitmqctl list_queues name messages_ready messages_unacknowledged
for i in 0 1 2; do
  docker compose exec -T rmq1 rabbitmq-queues quorum_status --vhost / "nidh.vaccination.p${i}"
done

# 2. Stop ONLY the current leader container (all 3 leaders were rmq1).
#    Do NOT delete the container or its named volume.
docker compose stop rmq1

# 3. Verify the 2 survivors maintain service. After leader election,
#    each queue should have rmq2 or rmq3 as leader and the other as voter.
docker compose ps
docker compose exec -T rmq2 rabbitmqctl cluster_status
docker compose exec -T rmq2 rabbitmqctl list_queues name messages_ready messages_unacknowledged
for i in 0 1 2; do
  docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / "nidh.vaccination.p${i}"
done

# 4. Restore the original broker promptly, whether checks passed or failed.
docker compose start rmq1
docker compose ps
docker compose exec -T rmq1 rabbitmqctl cluster_status
docker compose exec -T rmq1 rabbitmqctl list_queues name messages_ready messages_unacknowledged
```

**If any command errors while rmq1 is stopped, run `docker compose start rmq1` immediately before further troubleshooting.** Give leader election a few seconds and retry status only, rather than changing quorum membership.

## Interpretation

- **PASS (availability-only):** rmq2 and rmq3 remain in the cluster, each of the three queues elects a surviving leader, queue counts remain the same without consumers, and rmq1 rejoins on restart.
- **NOT PROVEN by depth alone:** Preservation of exact acknowledged UUIDs or payloads. Compare exact UUIDs against the JSON evidence from `evidence/raw/m2-rabbitmq/publisher_confirm_1795286811.json` using a separate non-destructive read/requeue or temporary consumer, and verify no duplication/loss before claiming message-level durability.
- **NOT PROVEN:** abrupt power loss, regional resilience, full at-least-once stream/DB pipeline, 20 repeated D1 cycles, or p95 performance.

### RabbitMQ source

[Quorum Queues: leader election and majority requirements](https://www.rabbitmq.com/docs/quorum-queues).
