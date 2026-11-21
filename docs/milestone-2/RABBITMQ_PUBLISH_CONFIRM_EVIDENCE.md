# Milestone 2 — RabbitMQ publisher confirmations and partition routing

**Observed:** Student-supplied terminal transcript on 21 November 2026.  
**Test:** `python test_publish_confirms.py --count 60` from `experiments/m2-rabbitmq`, Pika **1.5.0**, RabbitMQ **4.3.8**.  
**Purpose:** Non-destructive local smoke test on 3 durable quorum-queue partitions, 3 voting replicas each. This is an **M2 feasibility result**, not a full Milestone 3 or Annex C durability result.

| Partition | Queue-depth increase from test | Queue depth immediately after |
|---|---:|---:|
| `nidh.vaccination.p0` | +22 | 23 |
| `nidh.vaccination.p1` | +20 | 20 |
| `nidh.vaccination.p2` | +18 | 18 |
| **Total** | **+60** | **61** |

**Publisher-confirm outcome:** `60 / 60` successful blocking publisher-confirm calls and **PASS** on depth reconciliation. Client test used `channel.confirm_delivery()`, `mandatory=True`, durable quorum queues, `delivery_mode=2`, synthetic UUID `message_id` properties and child-based stable routing keys.

**Earlier failed test:** A script error incorrectly required `basic_publish()` to return `True` in Pika 1.5.0. In fact, the confirm-mode blocking method can return `None` for confirmed success, raising on Nack/unroutable. This may have left one real event in p0. The successful run measured *before/after* depth, so the extra event is not counted among the 60. The exact payload of the earlier event has not yet been checked; the explanation is consistent with observed counts, not a separately verified origin.

**Ignored raw evidence saved by student's machine:** `evidence/raw/m2-rabbitmq/publisher_confirm_1795286811.json`. This path is reported by the test and excluded from Git under `evidence/raw/`; it contains all 60 generated UUIDs. Preserve for future Annex C comparison; **this report has no access to the file contents**.

**Pika warning:** `BlockingConnection` deprecation is informational for 1.5.0, not a failed confirm. Consider new client interface in a later implementation task.

## Pass and unproven conditions

- [x] 60 messages sent to a declared `x-modulus-hash` exchange with publisher confirms on the client.
- [x] Each of three quorum queues received at least one event: 22/20/18.
- [x] Total depth grew by exactly 60 with no active consumer in this smoke test.
- [x] Client recorded 60 distinct generated UUIDs in a local JSON evidence file (based on script behavior; raw file was not independently inspected).
- [ ] Confirm same exact UUIDs readable following a leader-node outage and reconnection (queue counts alone cannot prove record identity).
- [ ] Demonstrate new leader election and two-of-three quorum availability with `rmq1` unavailable.
- [ ] Controlled SIGKILL/fault test, durable-recovery claim, repeated 20× Annex C test.
- [ ] Consumer ACK/idempotence, database persistence, full sent/ACK/DB reconciliation.
- [ ] Load-dependent p95 latency and throughput, host contention and combined DB memory.

## Decision

**Proceed to controlled single-broker failover smoke test.** No deletion/purge; avoid any command affecting other Docker Compose projects. Follow [FAILOVER_TEST_PLAYBOOK.md](../../experiments/m2-rabbitmq/FAILOVER_TEST_PLAYBOOK.md). Broker selection remains provisional pending failover and resource results.
