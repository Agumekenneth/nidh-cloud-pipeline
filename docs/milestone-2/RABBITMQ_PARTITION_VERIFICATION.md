# Milestone 2 — Three-partition quorum replication verified

**Evidence supplied:** Student's terminal output, 21 November 2026.  
**Test stage:** Replicated queue topology configured and inspected. **No publish/consumer data-flow or failover test has been executed yet.**

## Measured configuration and status

| Evidence | Value / observation | Conclusion |
|---|---|---|
| Cluster status | `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3` running and healthy in one RabbitMQ 4.3.8 cluster | Confirmed cluster formation (baseline in `RABBITMQ_CLUSTER_BASELINE.md`) |
| Exchange | `nidh.vaccination.partitions` of type `x-modulus-hash` | Three logical shard queues can be selected by the stable routing key when bindings remain unchanged |
| `nidh.vaccination.p0` | `quorum`, `running`, one leader, two follower **voters** | **3 of 3 voting replicas** present |
| `nidh.vaccination.p1` | `quorum`, `running`, one leader, two follower **voters** | **3 of 3 voting replicas** present |
| `nidh.vaccination.p2` | `quorum`, `running`, one leader, two follower **voters** | **3 of 3 voting replicas** present |
| Raft membership | For each queue, `rmq1=leader`, `rmq2=rmq3=follower`, all `voter`; each showed `Last Log Index=Last Written=Last Applied=Commit Index=2`, `Term=1` | Initial replicated metadata/log state aligned, but no application messages were published |
| Queue state | All `running` | Queue topology formed successfully |
| CLI notice | `Timeout: 60.0 seconds ...` precedes `Listing queues for vhost / ...` | Treat as CLI timeout setting banner, not a command failure; complete queue listings and quorum statuses were returned |
| Host resources | 2 physical cores, 4 logical CPUs; Docker VM ~7.66 GiB | RabbitMQ's summed 12 reported virtual cores do NOT mean 12 physical cores |

## Memory snapshot after three queues existed

| Running RabbitMQ container | CPU snapshot | Memory |
|---|---:|---:|
| rmq1 | 0.74% | 134.2 MiB |
| rmq2 | 0.80% | 122.5 MiB |
| rmq3 | 0.60% | 122.8 MiB |
| **Total** | **2.14%** summed instantaneous values | **379.5 MiB** |

From earlier pre-partition idle snapshot **361.7 MiB**, current **Calculated** difference = **+17.8 MiB**. Compared to Docker VM 7.656 GiB, RabbitMQ's three containers consume approximately **4.84%** at this point. The measurements do **not** account for full Docker overhead or predict memory usage with load.

**Leadership imbalance:** All three queues initially elected `rmq1` as leader. There are still two replicated followers per queue, but leadership is not yet balanced. RabbitMQ offers `rabbitmq-queues rebalance quorum`; consider it only after capturing clean publisher/read baseline, and record before/after status.

## Validation gates

- [x] 3 independently stoppable broker containers running in one cluster.
- [x] 3 separate logical vaccination queues, each type quorum and durable.
- [x] 3 current **voting replica members** per queue.
- [x] No missing replica or apparent split metadata in the supplied `quorum_status` output.
- [x] Record idle memory/CPU footprint.
- [ ] Verify `x-modulus-hash` actually distributes published synthetic records across **all three** queues (initial short smoke test).
- [ ] Verify positive publisher confirmations to RabbitMQ quorum queues, with routing mandatory and message delivery mode persistent.
- [ ] Measure ACK latency and publish throughput (not from this topology check).
- [ ] Stop the current leader and prove acknowledged messages remain; reconnect and verify leadership/recovery.
- [ ] Run 20 Annex C D1 repeated ACK-then-kill tests and sent/ACK/DB reconciliation only with full prototype.
- [ ] Verify independent sensor traffic and broker resource isolation.
- [ ] Confirm DB three-node replication and demonstrate full local stack within laptop resource limits.

## Rationale and sources

- RabbitMQ, “Modulus Hash Exchange,” https://www.rabbitmq.com/docs/modulus-hash-exchange — routing key to partition.
- RabbitMQ, “Quorum Queues,” https://www.rabbitmq.com/docs/quorum-queues — consensus voter membership, leader/follower status and optional leader rebalance.
- Pika, “Mandatory Publishing,” https://pika.github.io/pika/latest/examples/blocking_publish_mandatory/ — confirmed and mandatory publication.

**Next controlled task:** run `test_publish_confirms.py` after installing `pika` in an isolated Python virtual environment; script creates only synthetic messages and writes its ID/confirm evidence to a Git-ignored local folder. It does not stop any container or consume queue contents.
