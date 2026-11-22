# Milestone 3 — one-command warm startup, student execution evidence

**Observed:** 2026-11-22 (EAT; exact terminal execution time not separately recorded).  
**Branch:** `milestone-3`.  
**Status:** **PASS for initial warm-start command execution.** Background worker readiness/end-to-end behavior after launch still needs a separate check. This is **not** clean-clone bootstrap.

## Student terminal command

```bash
bash prototype/start_m3.sh
```

## Student-reported stdout

```text
INFO: Starting EXISTING NIDH infrastructure without recreation or volume changes.
[+] Running 1/1
 ✔ Container nidh-m2-rabbitmq-rmq1-1  Healthy 0.5s
INFO: PASS: 3 RabbitMQ nodes healthy and 3 CockroachDB nodes running.
PASS: Existing nidh_m3 schema reachable.
INFO: PASS: nidh.m3.vaccination.p0 has three voting members and one leader.
INFO: PASS: nidh.m3.vaccination.p1 has three voting members and one leader.
INFO: PASS: nidh.m3.vaccination.p2 has three voting members and one leader.
INFO: PASS: nidh.m3.sensor.readings has three voting members and one leader.
INFO: Reusing existing FastAPI on localhost:8000.
INFO: Started vaccination worker (PID 7987); log: evidence/raw/m3-runtime/vaccination.log.
INFO: Started sensor worker (PID 8036); log: evidence/raw/m3-runtime/sensor.log.
INFO: PASS: M3 warm startup complete; all persistent Docker volumes preserved.
INFO: Dashboard: http://127.0.0.1:8000/dashboard
INFO: Metrics: http://127.0.0.1:8000/metrics/detailed
INFO: NOTE: role-based reads require valid NIDH_ANALYST_TOKEN, NIDH_OFFICER_TOKEN, NIDH_OFFICER_DISTRICT in API environment.
INFO: LIMIT: this is a previously provisioned warm start, not a fresh installation or fault/durability test.
```

**Interpretation:** An already-running local NIDH deployment was reused, existing 3+3 Docker nodes and database schema were verified, all four M3 quorum queues reported 3 voters and 1 leader, and the two host workers were launched by the script. The startup command returned to the terminal normally. There was no reported volume deletion or recreation; the script was deliberately designed to use `docker compose start`, not recreate containers. FastAPI was already running and was reused.

**Further checks needed before final M3 acceptance:** confirm both managed workers remain alive and have subscribed to their queues via `evidence/raw/m3-runtime/{vaccination,sensor}.log`; run a new controlled end-to-end synthetic smoke and confirm DB receipts and mock sensor alerts; ensure role-based read credentials are supplied in API environment for full demo. Finish README/provenance/AI-use log, final demonstration recording, and `m3-prototype` tag as authorized by exam timing.

This evidence derives from **student-pasted terminal output**, not an independent execution by ChatGPT. Significant AI assistance with startup script and documentation must be declared in milestone submission.
