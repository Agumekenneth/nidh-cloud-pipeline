# M3 reproducible warm startup (existing local volumes)

**Status:** Student verified Bash syntax and read-only live `status` on 2026-11-22; execution of the default warm-start mode was not newly verified in this session. This is a **non-destructive warm startup** for an already-provisioned synthetic environment, not a fresh clone install, a full orchestration platform, or an M4 fault test.

The repo has three Compose files:
- `experiments/m2-rabbitmq/compose.yaml`: existing 3-node RabbitMQ cluster, used by M3.
- `experiments/m2-cockroachdb/compose.yaml`: existing 3-node CockroachDB cluster, used by M3.
- `experiments/m2-couchdb/compose.yaml`: M2 comparison pilot, **excluded** from M3 startup.

There are three host Python processes for the working prototype: FastAPI (`ingestion.app:app`, with sensor/read routers), vaccination worker (`worker.processor`) and separate sensor worker (`sensors.worker`). The Docker services and processes remain separate to preserve existing evidence and avoid expanding the stack after the observed RabbitMQ OOM incident.

## Commands

From repository root, with Docker Desktop running and after `git pull --ff-only origin milestone-3`:

```bash
bash -n prototype/start_m3.sh
bash prototype/start_m3.sh status
```

The first command checks Bash syntax and the second validates **existing**, healthy three-node RabbitMQ, three running CockroachDB containers, SQL tables, and 3/3 voting memberships/leader on all four M3 queues. `status` does not stop, start, recreate, purge or initialize any services. It reports whether the FastAPI metrics route is reachable.

After verifying these, the warm-start entry point is:

```bash
bash prototype/start_m3.sh
```

It uses `docker compose ... start` on previously created Docker containers (never `up --force-recreate` or `down -v`), waits for health, verifies DB and Raft queues, checks whether port 8000 already hosts the expected FastAPI routes, and launches only missing host workers when possible. New background API/worker logs and managed PIDs are placed in ignored `evidence/raw/m3-runtime/`. Existing manual terminals are not deliberately stopped.

**Limitations and operational cautions:**
- The script requires the student's trusted, ignored local `experiments/m2-rabbitmq/.env`, a previously initialized `nidh_m3` database, predeclared M3 quorum queues, and a pinned `prototype/.venv`. It cannot bootstrap a new clone.
- Existing Uvicorn on port 8000 must be the NIDH app. The script checks NIDH health and monitoring routes, not the process identity; if a different app imitates these routes, it cannot distinguish it.
- Detected existing manual workers may have stale code or stale credentials. For exam/demo use, verify their terminals and logs.
- The API must be started with local mock RBAC tokens for protected read routes; if it was already started without those tokens, the script **will not overwrite the running API**. Retrieve and configure those tokens separately, without committing or echoing secrets.
- This startup script is not an automatic failover controller and does not prove no-loss reliability, cold boot, performance, or physical failure-domain isolation.
- Memory pressure remains a risk on this Mac. Verify docker resource usage; avoid modifying other Docker projects.

## Completion gate

On 2026-11-22 the student reported `bash -n prototype/start_m3.sh` completed without errors and `bash prototype/start_m3.sh status` passed: three healthy RabbitMQ nodes, three running CockroachDB nodes, reachable `nidh_m3` schema, 3/3 voting members with leaders for four M3 queues, and responding FastAPI on localhost:8000. The read-only status command changed no processes or containers. A **fresh invocation of the default warm-start command** has not been independently observed in this session and must not be marked verified solely from this status check. Final M3 also requires accurate documentation, student-reviewed AI-use and contribution records, demonstration and tagged commit. Final M3 requires an accurate README, third-party provenance, AI-use declaration, demonstration and tagged commit.
