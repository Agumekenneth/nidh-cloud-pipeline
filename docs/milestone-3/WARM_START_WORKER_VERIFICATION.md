# Milestone 3 — warm-start worker readiness verification

**Student observation:** 2026-11-22 (EAT; logs timestamp 18:23:50–18:23:51).  
**Branch:** `milestone-3`.  
**Status:** PASS — both newly launched background worker processes existed and established AMQP connections/subscriptions.

## Student terminal checks

```bash
ps -p 7987,8036 -o pid=,stat=,command=
tail -n 12 evidence/raw/m3-runtime/vaccination.log
tail -n 12 evidence/raw/m3-runtime/sensor.log
```

Observed:
- PID **7987**, `S` state, Python worker process. At `2026-11-22 18:23:50,262` vaccination worker logged `Listening on nidh.m3.vaccination.p0, nidh.m3.vaccination.p1, nidh.m3.vaccination.p2; Ctrl+C stops after current callback`. The preceding Pika connection workflow succeeded and opened channel 1 to `127.0.0.1:5673`.
- PID **8036**, `S` state, Python sensor worker process. At `2026-11-22 18:23:51,292` sensor worker logged `Listening on independent queue nidh.m3.sensor.readings`. The preceding Pika connection workflow succeeded and opened channel 1 to `127.0.0.1:5673`.
- Sensor startup also logged the **assumed** 2.0–8.0 °C safe range; this is a prototype assumption, not a clinically validated rule from the examination.
- Both workers displayed a non-fatal **Pika 1.5.0 `BlockingConnection` deprecation warning** about Pika 2.0, which is a future maintenance concern, not a present startup failure.

This completes the warm-start verification checkpoint for worker liveness and queue subscription. **Not yet established at this step:** that these workers successfully process a *new* synthetic record after startup, worker automatic recovery after process crashes, alert correctness under new traffic, or the complete Annex C durability guarantees. Follow with an end-to-end smoke test and per-run receipts check.

Source: student-shared terminal outputs, not independently executed by ChatGPT on their Mac. Significant AI assistance with scripts and documentation must be disclosed.
