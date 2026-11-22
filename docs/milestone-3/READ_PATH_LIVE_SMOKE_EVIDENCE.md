# Milestone 3 — live read API and CockroachDB audit checkpoint

**Student-reported test date:** 2026-11-22 (EAT)  
**Branch:** `milestone-3`  
**Result:** **PASS** — local, in-process FastAPI TestClient integration with **real CockroachDB queries and audit writes**. This is **not** a real browser interaction, network-bound Uvicorn performance test or E3 load test.

## Reproduction

From the repository root, with the project Python virtual environment active and the existing three-node CockroachDB cluster running:

```sh
git pull --ff-only origin milestone-3
PYTHONPATH=prototype python prototype/read/live_smoke.py
```

The script creates temporary, randomly generated mock tokens in its process environment; no real patient, health-worker or credential data is used. It connects to the local `nidh_m3` database, writes synthetic read audit events and does not modify vaccination/sensor records.

## Observed terminal outcomes

The student reported the following lines:

```text
PASS: missing mock token denied (HTTP 401)
PASS: national analyst allowed
PASS: national analyst receives national scope
PASS: assigned district officer allowed
PASS: officer data restricted to D001
PASS: officer repeat query served from cache
PASS: officer denied other district (HTTP 403)
PASS: all three authorized reads durably audited, including cache hit
PASS: cross-district denial durably audited
PASS: national count returned from live CockroachDB
PASS: M3 read API -> authorized cached SQL summaries -> durable read audit
LIMIT: local in-process HTTP test; not dashboard browser or E3 load test.
```

## Interpretation and limits

**Verified in this run:** 401 on missing credentials; national analyst national scope; district officer D001-only scope; repeated officer query served from in-process cache; 403 for officer request to D002; matching durable SQL audit rows for three permitted reads (including cache hit) and one forbidden cross-district request.

**Not yet verified:** actual browser/dashboard interaction; Uvicorn deployment with role tokens; 200 concurrent users (E3), p95<=2 s, <=60 s visibility after ingestion, cache behavior across multiple API instances, actual production identity or TLS/encryption. The current mock tokens and CockroachDB `--insecure` configuration are **local synthetic-data experiments only**.

**Evidence provenance:** Transcription of the student's terminal output provided in chat; ChatGPT did not directly execute commands on the student's MacBook. All significant AI assistance must be declared in each examination submission.
