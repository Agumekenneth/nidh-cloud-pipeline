# Milestone 3 — audited, role-scoped reads and minimal dashboard

**Status: implemented, not yet tested on the student's Mac.** All records must
be wholly synthetic. This is a local prototype with MOCK credentials and
CockroachDB running in insecure mode, **not production security compliance**.
Never use real patient or staff data.

## Scope

- `GET /dashboard`: small browser page for interacting with the local read API.
- `GET /v1/reads/summary`: national analyst sees all district counts; district
  officer sees only their assigned district.
- `GET /v1/reads/districts/{district}`: district aggregates with enforced scope.
- `GET /v1/reads/facilities/{facility}`: count of synthetic vaccination rows;
  district officer's SQL query is filtered to their district.
- `nidh_m3.public.read_audit`: auditable rows for authorized requests and
  authenticated attempts to access another district.
- In-process cache for national/district summary (TTL 5 seconds, up to 151 keys).
  Cache hits **still** generate a durable audit entry; no client response cache.

**Technical limitation:** Counts here are *observed vaccination doses*, not a
population-based percentage of coverage; no denominator has been modelled.
Read freshness is bounded by server cache expiry (5 s), subject to DB read
availability and actual worker lag. No production p95 response latency or
60-second end-to-end visibility result has been measured yet.

## Create audit table

From repository root with the existing three-node CockroachDB cluster running:

```bash
docker compose -f experiments/m2-cockroachdb/compose.yaml \
  exec -T roach1 ./cockroach sql --insecure --host=roach1:26257 \
  < prototype/read/schema.sql
```

## Configure local MOCK tokens

Do not commit tokens. Generate new random tokens in a trusted local terminal,
and configure **only the API server terminal**. They do not need to be exposed
to RabbitMQ or processor services.

```bash
export NIDH_ANALYST_TOKEN="SYN-$(openssl rand -hex 24)"
export NIDH_OFFICER_TOKEN="SYN-$(openssl rand -hex 24)"
export NIDH_OFFICER_DISTRICT="D001"
```

To use the dashboard, copy the required mock token directly from the terminal
variable on this computer. Avoid including it in screenshots, chat, commits, or
persistent logs. Example local clipboard command on macOS (no terminal echo):

```bash
printf '%s' "$NIDH_ANALYST_TOKEN" | pbcopy
```

Then start/restart FastAPI **from the same shell** so it receives those variables:

```bash
source prototype/.venv/bin/activate
set -a
source experiments/m2-rabbitmq/.env
set +a
PYTHONPATH=prototype python -m uvicorn ingestion.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/dashboard`, paste the local token into the
password field, and choose a district. The browser page **does not** persist
the token in localStorage/cookies or place it in the URL. Do not publicly
expose the localhost-only server.

For role checks:
- Analyst token + no district => all districts
- Officer token + no district => only D001
- Officer token + D002 => 403 and a denied read-audit row
- Missing or incorrect token => 401; unrecognized tokens cannot be attributed
  to a valid role, so these requests do not generate a role-specific audit row.

## Verify offline tests

```bash
PYTHONPATH=prototype python -m pytest -q \
  prototype/ingestion/tests prototype/worker/tests \
  prototype/sensors/tests prototype/read/tests
```

Expected suite size is 29 tests based on current files; verify on the Mac.

## Read-audit inspection

```bash
docker compose -f experiments/m2-cockroachdb/compose.yaml \
  exec roach1 ./cockroach sql --insecure --host=roach1:26257 \
  -e "SELECT role, scope, resource, outcome, count(*) AS requests
      FROM nidh_m3.public.read_audit
      GROUP BY role, scope, resource, outcome
      ORDER BY role, scope, resource, outcome;"
```

**Exam limits:** This demonstrates initial mock RBAC, aggregate cache and
read-audit mechanisms. It does not demonstrate production encryption, verified
multi-user load, p95<2s, 60s visibility, or E3's 200 concurrent users. The
student must keep raw evidence and declare significant AI assistance.
