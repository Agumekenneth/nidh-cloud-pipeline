# M2 — RabbitMQ three-node idle baseline (21 November 2026)

**Evidence type:** student-provided terminal output; measurements captured on the local MacBook after `docker compose up -d`. This is **measured at idle only**. No vaccination partition, quorum-queue replica, publisher-confirm, fault-test or performance requirement was demonstrated by this output.

## Cluster verification (student-provided)

| Check | Observed |
|---|---|
| Compose project | `nidh-m2-rabbitmq` |
| Container image | `rabbitmq:4.3.8-management` |
| Nodes | `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3` |
| Health checks | All 3 reported `healthy` |
| Cluster membership | All 3 appear under both `Disk Nodes` and `Running Nodes` in `rabbitmqctl cluster_status` |
| Broker / Erlang | RabbitMQ 4.3.8 / Erlang 27.3.4.19 on all nodes |
| Alarms | None |
| Network partitions | None |
| CPU report | Cluster-wide 12 cores is an **aggregate of three containers each reporting 4 logical CPUs on one MacBook**. Actual host: 2 physical cores, 4 logical threads. Not 12 independent physical cores. |

## Memory snapshot (`docker stats --no-stream`)

| Container | Memory (MiB) | CPU (%) | Container limit |
|---|---:|---:|---:|
| rmq1 | 127.9 | 1.15 | 1 GiB |
| rmq2 | 115.9 | 2.86 | 1 GiB |
| rmq3 | 117.9 | 1.03 | 1 GiB |
| **RabbitMQ total** | **361.7** | **5.04 aggregate instantaneous** | 3 GiB sum of limits |
| Loyce Mailpit (unrelated) | 36.18 | 0.00 | Docker guest limit |
| Loyce PostgreSQL (unrelated) | 44.33 | 0.00 | Docker guest limit |
| Floci (unrelated) | 197.6 | 1.68 | Docker guest limit |

The RabbitMQ containers together use **361.7 MiB ≈ 0.353 GiB** at this snapshot, about **4.6% of Docker's 7.656 GiB assigned memory**. The sum of all six container memory readings is **639.81 MiB**; this excludes Docker VM overhead, cache and other memory consumers. CPU percentages are instantaneous per-container readings, not an independently measured 12-core machine.

## Interpretation / next gate

**PASSED:** actual cluster membership and three individual healthy RabbitMQ processes, no observed alarm or network partition.

**NOT YET PROVEN:** partitioned message topology, replication factor 3 per partition, majority publisher confirms, recovery after leader failure, confirmed-message retention after SIGKILL, p95 ingestion latency, peak RAM, and simultaneous operation with a three-node database.

**Next step:** execute [setup_partitions.py](../../experiments/m2-rabbitmq/setup_partitions.py) in the pilot directory, then inspect each quorum queue with `rabbitmq-queues quorum_status --vhost / NAME`. The setup must not be counted as successful until output shows the actual 3-member replicas for each logical partition.

**No unrelated Loyce or Floci containers/volumes have been modified by this check.**
