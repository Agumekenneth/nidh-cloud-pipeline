# M2 broker feasibility test — isolated three-node RabbitMQ cluster

**Status:** Three-node cluster **started and verified in student output (21 Nov 2026)**; partitioning, replicated queue membership and failover remain untested. **Not** a completed M3 broker component, an accepted stack selection, or evidence of passing the exam. Docker Compose project name: `nidh-m2-rabbitmq`. All containers/volumes belong to this separate project; existing Loyce/Floci resources are not touched.

## Rationale

- Candidate: **RabbitMQ 4.3 quorum queues with a built-in `x-modulus-hash` exchange**, so one logical vaccination event stream can be *statically* partitioned across 3 bound quorum queues. Each intended queue must have **3 voting replicas** on distinct RabbitMQ nodes, with publisher confirms and explicit manual consumer acknowledgements.
- Quorum queues are disk-`fsync`-confirmed on a majority, unlike RabbitMQ Streams, which do not explicitly fsync a confirmed message. This supports stronger **confirmed-write** durability, but does not eliminate application-level duplicate/retry or whole-host failure.
- This first pilot **only starts three cluster nodes**. Creation/verification of three quorum-queue partitions comes **after** the initial resource/cluster check. Do not claim compliance from process count alone.
- RabbitMQ's built-in `x-modulus-hash` was introduced in 4.3. It gives stable per-key routing while the bound queue set remains unchanged; adding/removing a queue can reshuffle keys.
- The exam calls for at least 3 logical queue/stream partitions plus 2 replicated stoppable brokers, so the student must demonstrate a **shard-routing topology** with effective replica placement, not merely declare three unrelated queues.

## Environment and safety prerequisites

- Docker Desktop running; >=3 GiB headroom for the three container limits; don't assume container limit equals expected use.
- Local MacBook: 2 physical cores, 4 logical CPUs, 16 GiB host RAM reported, Docker VM ~7.66 GiB; actual service usage unmeasured.
- Ports are **localhost-only** and intentionally different from usual RabbitMQ defaults: management `http://127.0.0.1:15682`, AMQP `127.0.0.1:5673`.
- Do not use any real health records or production credentials. RabbitMQ cluster communication is **not protected by TLS** in this isolated local pilot; production TLS is a separate M2 security requirement.
- Do not run `docker system prune`, `docker volume prune`, or `docker compose down --volumes` without intentional evidence retention and data-deletion decisions.

## Start and initial cluster check — in this directory

Generate per-project secrets once (the `.env` file is gitignored); this does not overwrite an existing `.env`:

```bash
python3 - <<'PY'
from pathlib import Path
import secrets
p = Path(".env")
if p.exists():
    raise SystemExit(".env exists; leaving it unchanged")
p.write_text(
    "NIDH_RMQ_COOKIE=" + secrets.token_hex(32) + "\n" +
    "NIDH_RMQ_USER=nidh_lab\n" +
    "NIDH_RMQ_PASSWORD=" + secrets.token_urlsafe(24) + "\n"
)
print("Created local credentials in .env (not displayed).")
PY

docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec rmq1 rabbitmqctl cluster_status
docker stats --no-stream
```

**Stop at this gate.** Look for **3 running RabbitMQ nodes** (not three independent one-node clusters), and record actual container CPU/RAM. A health check alone proves only a running node.

## Verified cluster results (21 November 2026)

The user's terminal showed all three RabbitMQ 4.3.8 nodes healthy and members of one cluster, with no alarms/partitions. Idle aggregate RabbitMQ memory was **361.7 MiB**. See [measured baseline](../../docs/milestone-2/RABBITMQ_CLUSTER_BASELINE.md). This **does not verify message partitioning or quorum data replication**.

## Next step — create three logical quorum-queue partitions

From this directory, while the three nodes are healthy:

```bash
python3 setup_partitions.py
docker compose exec rmq1 rabbitmqctl list_queues name type state
for i in 0 1 2; do
  docker compose exec rmq1 rabbitmq-queues quorum_status --vhost / "nidh.vaccination.p${i}"
done
docker stats --no-stream
```

The script uses **only Python's standard library** and the management API at `127.0.0.1:15682`, reads local `.env` secrets without displaying them, and configures one `x-modulus-hash` exchange with three bindings to **durable quorum queues, initial group size 3**. Declaring a queue with three intended members does **not** prove three actual online replicas: inspect the quorum-status commands. The script is repeatable without intentionally deleting resources. Do not run destructive fault tests yet.

## What comes after a healthy cluster

1. Declare a dedicated `x-modulus-hash` exchange and 3 durable quorum queues (`vaccination.partition.0..2`), each with explicit three-member initial group size.
2. Bind each partition once to the exchange. Publish with a stable routing key derived from the logical vaccination key or hashed UUID. Verify the same key always reaches the same logical partition.
3. Use management/CLI to verify three quorum replicas per queue and different queue leaders distributed across members (where practical).
4. Publish a batch with publisher confirms, stop one broker node, test the majority's survival, restart, replay stable UUIDs and reconcile. **Do not run the destructive kill tests before collecting a baseline.**
5. Repeat resource test for CouchDB separately, then both clusters jointly. Keep every result labelled **Measured**, **Assumed**, or **Calculated**.

## Publisher confirmation script correction — 21 Nov 2026

The first `python test_publish_confirms.py --count 60` attempt stopped after one record with `FAILED: No positive broker confirmation for record ...`. This was an **incorrect test assertion**, not evidence of broker Nack: `pika.BlockingChannel.basic_publish()` with `channel.confirm_delivery()` returns `None` when successful in Pika 1.5.0, and raises `UnroutableError` or `NackError` for non-confirmed/unroutable cases. The earlier script demanded `True`. **A single event may have been persisted before the false-negative failure; do not delete it or purge the queues.** The corrected script takes a fresh before/after queue-depth baseline, preserving earlier messages.

To repeat the smoke test safely after pulling `agume`:

```bash
python -m pip install -r requirements.txt
python test_publish_confirms.py --count 60
```

The Pika `BlockingConnection` deprecation warning is non-fatal. This smoke test does **not** prove node-failure durability, at-least-once consumer correctness or full-system RPO.

## Useful non-destructive commands

```bash
docker compose logs --tail=80 rmq1 rmq2 rmq3
docker compose exec rmq1 rabbitmqctl cluster_status
docker compose ps
docker stats --no-stream
docker compose stop             # preserve volumes; services can be restarted
```

The user must inspect the output before approving this broker design.

## Primary documentation

- https://www.rabbitmq.com/docs/quorum-queues
- https://www.rabbitmq.com/blog/2025/01/17/how-are-the-messages-stored
- https://www.rabbitmq.com/docs/modulus-hash-exchange
- https://www.rabbitmq.com/docs/cluster-formation
- https://hub.docker.com/_/rabbitmq
