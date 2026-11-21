# M2 CockroachDB three-node startup and joint resource baseline

**Source:** Student-provided terminal transcript, 21 November 2026. **State:** Three CockroachDB processes running **BEFORE** `cockroach init`. Values are one instantaneous `docker stats --no-stream` snapshot; not a sustained-load benchmark.

## Three-node startup

Image `cockroachdb/cockroach:v26.2.12`; Compose project `nidh-m2-cockroachdb`, separate from RabbitMQ and other projects. Logs from all three nodes show `INFO: initial startup completed` and `wait for cockroach init`. A warning says nodes cannot yet contact an *initialized* cluster. This is expected pre-initialisation, **not proof of distributed cluster health**.

All three nodes are configured with `--insecure`, appropriate **only for isolated synthetic testing**; log warnings correctly state security controls are disabled. The combined SQL/RPC listener is deprecated and must be addressed before any longer-lived build.

## Snapshot of simultaneous RabbitMQ and CockroachDB containers

| Container | CPU instantaneous | Memory snapshot |
|---|---:|---:|
| CockroachDB roach1 | 13.25% | 182.8 MiB |
| CockroachDB roach2 | 12.22% | 232.9 MiB |
| CockroachDB roach3 | 9.81% | 231.7 MiB |
| **CockroachDB subtotal** | **35.28%** summed | **647.4 MiB** |
| RabbitMQ rmq1 | 0.51% | 122.3 MiB |
| RabbitMQ rmq2 | 74.49% | 167.6 MiB |
| RabbitMQ rmq3 | 50.80% | 172.8 MiB |
| **RabbitMQ subtotal** | **125.80%** summed | **462.7 MiB** |
| Existing Mailpit | 0.00% | 36.43 MiB |
| Existing Loyce Postgres | 0.00% | 44.33 MiB |
| Existing Floci | 0.03% | 195.6 MiB |
| **All nine container total** | **161.11%** summed instantaneous | **1,386.46 MiB ≈ 1.354 GiB** |

The student's Docker VM allocation is ~7.656 GiB. Container memory alone amounts to about **17.7%** of that allocation. **Caution:** The sum of the memory *limits* (not usage) is higher than the observed total, and container stats do not capture all VM/system overhead. A single reading does not prove peak resource viability.

**Notable concern:** RabbitMQ rmq2/rmq3 CPU of 74.49%/50.80% despite no intended workload. May be transient Raft activity, queue diagnostic/requeue overhead, or other scheduling. Capture a second snapshot after CockroachDB cluster initialization and investigate if sustained.

## Next acceptance gate

1. Initialise exactly **once** with `docker compose exec roach1 ./cockroach init --insecure --host=roach1:26257` (only for fresh never-initialised volumes).
2. Run `docker compose exec roach1 ./cockroach node status --insecure --host=roach1:26257` and confirm **3 live nodes**.
3. Re-check `docker compose ps -a`, `docker stats --no-stream`, node status and any memory limit/OOM events.
4. Later verify actual three-replica range placement, SQL transaction/uniqueness behavior, failover, license and load.

**Do not claim an operational three-node CockroachDB cluster from these startup logs alone.**
