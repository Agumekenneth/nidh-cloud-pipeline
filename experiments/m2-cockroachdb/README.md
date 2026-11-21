# Milestone 2 — CockroachDB three-node feasibility pilot

**Status:** Compose configuration committed, not executed. This is a local, **synthetic-data-only**, insecure first-boot pilot. The student must measure resource use and inspect logs before initialising the CockroachDB cluster.

## Why

CockroachDB is the preferred database *candidate* for NIDH: SQL transactions, enforceable logical-dose uniqueness, and serializable conflict handling suit the exam's UUID reconciliation and concurrent-edit requirements. The three-node cluster's replication, licensing, and suitability within Docker's 7.66 GiB RAM budget are **not yet proven**.

This pilot runs **three independent, stoppable database containers** with separate named volumes. Their project name is `nidh-m2-cockroachdb`; RabbitMQ, Loyce and Floci projects are untouched. CockroachDB nodes share an isolated Docker Compose network.

## Initial startup: do this and stop for review

From the existing `experiments/m2-couchdb` directory after removing CouchDB:

```bash
cd ../..
git switch agume
git pull --ff-only origin agume
cd experiments/m2-cockroachdb
docker compose config --quiet
docker compose up -d
docker compose ps -a
docker stats --no-stream
docker compose logs --tail=40 roach1 roach2 roach3
```

**Do not run `cockroach init` until the three containers are stable and host memory is acceptable.** Only one node should initialise a new cluster, **once**. No application database or patients exist at this stage.

### Configuration

- Image: `cockroachdb/cockroach:v26.2.12`, pinned tag (Docker's actual image digest can be recorded after pull).
- One node per container, each with a **1536 MB RAM limit**. The **sum of limits is not actual usage**; actual memory pressure matters.
- Each node has `--cache=128MiB` and `--max-sql-memory=128MiB`; these are tuning parameters, **not total process memory caps**.
- SQL address: `127.0.0.1:26259`, DB Console: `http://127.0.0.1:18080`. Only `roach1` publishes host ports and both are bound to localhost.
- `--insecure` is **not acceptable in production**. Never put real patient records, credentials or externally accessible services on this cluster. The production design must include certificates, authentication, RBAC, audit and encryption.
- Three containers on one MacBook do **not** simulate failure of three independent hosts or AZs.

### Resource check gate

The student host has **2 physical cores / 4 logical processors**, 16 GiB physical RAM and ~7.66 GiB Docker VM RAM. The RabbitMQ pilot currently consumes about 0.36–0.38 GiB at idle; unrelated services (Loyce DB, Mailpit, Floci) remain live. Measure the *actual* CockroachDB memory and CPU after all three have started; if unstable, use `docker compose stop` (preserves volumes). Never use `docker system prune` or `docker volume prune`.

### Subsequent steps (after startup approval)

```bash
# Initialise exactly once — ONLY after confirming each CockroachDB node is running.
docker compose exec roach1 ./cockroach init --insecure --host=roach1:26257

# Check membership and health.
docker compose exec roach1 ./cockroach node status --insecure --host=roach1:26257
```

Then create an entirely synthetic SQL table with canonical dose uniqueness and submission receipt records, inspect zone/range replica placement (3 replicas), and test deliberate single-node failover and transaction conflicts. Cluster formation, SQL correctness, effective license and resource budgets are separate gates; **do not infer them from `docker compose up` success**.

### License limitation

Current CockroachDB self-hosted editions have license-key conditions; do not assume the 7-day grace period suffices for an entire course exam or that a free academic license is automatic. Verify eligibility and whether telemetry/registration is required: https://www.cockroachlabs.com/docs/stable/licensing-faqs.

## References

- CockroachDB, [Start a Local Cluster](https://www.cockroachlabs.com/docs/stable/start-a-local-cluster.html)
- CockroachDB, [`cockroach start`](https://www.cockroachlabs.com/docs/stable/cockroach-start.html)
- CockroachDB, [Licensing FAQs](https://www.cockroachlabs.com/docs/stable/licensing-faqs)
