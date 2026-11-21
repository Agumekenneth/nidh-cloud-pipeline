# Milestone 2 — CockroachDB cluster initialisation and six-node resource verification

**Date:** 21 November 2026  
**Evidence:** User-supplied local terminal output on macOS, with Docker Compose project `nidh-m2-cockroachdb` and RabbitMQ `nidh-m2-rabbitmq` running concurrently.  
**Important distinction:** Measured idle resource snapshot after one-time cluster initialisation; no application table or three-replica data placement has been verified yet.

## Cluster initialisation

Command:
```bash
docker compose exec roach1 ./cockroach init --insecure --host=roach1:26257
```
Observed output: `Cluster successfully initialized`.

Command:
```bash
docker compose exec roach1 ./cockroach node status --insecure --host=roach1:26257
```
Observed three rows:

| Node ID | Address | Build | is_available | is_live |
|---|---|---|---|---|
| 1 | roach1:26257 | v26.2.12 | true | true |
| 2 | roach2:26257 | v26.2.12 | true | true |
| 3 | roach3:26257 | v26.2.12 | true | true |

`docker compose ps -a` reported all three containers `Up 7 minutes`.

## Post-init single snapshot

| Container | CPU snapshot | Memory |
|---|---:|---:|
| roach1 | 22.50% | 279.1 MiB |
| roach2 | 20.20% | 387.5 MiB |
| roach3 | 20.40% | 410.6 MiB |
| **CockroachDB subtotal** | **63.10% summed** | **1,077.2 MiB** |
| rmq1 | 0.82% | 122.4 MiB |
| rmq2 | 1.42% | 118.8 MiB |
| rmq3 | 0.79% | 125.3 MiB |
| **RabbitMQ subtotal** | **3.03% summed** | **366.5 MiB** |
| Mailpit | 0.00% | 36.43 MiB |
| Loyce PostgreSQL | 0.01% | 44.33 MiB |
| Floci | 0.02% | 195.6 MiB |
| **All nine containers** | **66.16% summed instantaneous** | **1,720.06 MiB (~1.68 GiB)** |

Compared with CockroachDB's pre-init snapshot **647.4 MiB**, post-init total was **1,077.2 MiB**, or **+429.8 MiB**. The measured sum across all containers was ~21.9% of the ~7.656 GiB Docker VM allocation. Container stats omit some virtual-machine/system overhead and are not representative of peak load. RabbitMQ's previously observed high CPU was absent from this new instantaneous snapshot.

## Pass criteria and limitations

- [x] Cluster initialised **once** successfully.
- [x] Three independently stoppable CockroachDB containers running.
- [x] Three nodes `is_available=true` and `is_live=true` in `cockroach node status`.
- [x] CockroachDB and RabbitMQ running simultaneously on host under observed idle usage.
- [ ] Actual **3 voting replicas for an application data range** across three separate node IDs.
- [ ] SQL transaction uniqueness, retries, receipts and concurrent edits.
- [ ] Database fault/recovery and read/write availability under node failure.
- [ ] CPU and peak RSS under scaled ingest/read workload.
- [ ] Appropriate license for self-hosted three-node testing beyond grace window.
- [ ] Secure production configuration: current `--insecure` is only for isolated synthetic local trials.

**Next acceptance gate:** Create a synthetic-only `nidh_m2_lab` table, write one synthetic row and inspect `SHOW RANGES ... WITH DETAILS` for three actual voting replicas. This should not be conflated with a mere three-member cluster. Do not use real health information.

**Documentation:** Cockroach Labs, “Range Replication,” https://www.cockroachlabs.com/glossary/distributed-db/range-replication/; “Licensing FAQs,” https://www.cockroachlabs.com/docs/stable/licensing-faqs.
