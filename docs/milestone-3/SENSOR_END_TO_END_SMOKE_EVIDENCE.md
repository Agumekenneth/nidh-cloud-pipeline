# Milestone 3 — Sensor end-to-end smoke-test evidence

**Run date (student terminal):** 2026-11-22 (EAT)  
**Branch:** `milestone-3`  
**Result:** PASS, one sequential synthetic-only smoke test  
**Provenance:** Transcribed from student-supplied Mac terminal output. ChatGPT did not independently execute the test on the student's Mac.

## Procedure

```bash
PYTHONPATH=prototype python prototype/sensors/smoke_test.py
```

The script submitted two distinct synthetic sensor readings (5°C nominal and 10°C abnormal under an **assumed**, configurable 2–8°C threshold), then replayed the abnormal reading.

## Observed output

- Sensor: `SYN-SENSOR-1564` (wholly synthetic)
- Reading timestamps (UTC): `2026-11-22T12:42:25.599462+00:00` and `2026-11-22T12:42:26.599462+00:00`
- RabbitMQ positive publisher confirmations: **3/3**
- CockroachDB rows verified by the script: **2 distinct `sensor_readings`**
- Duplicate replay: **no additional stored reading**
- `mock_sms_alerts`: **exactly 1 row**, referencing the abnormal reading
- Test printed: `PASS: exactly one MOCK SMS alert, no external SMS transmission`
- Script warned: `LIMIT: sequential smoke only; not a full durability/throughput test.`

## Interpretation and limits

The observed run demonstrates a basic separation of sensor processing from vaccination processing, a persisted normal and out-of-range reading, an idempotent retry, and one mock alert. It does **not** prove isolation under sustained concurrent load, queue failure recovery, 20-run D1 ACK durability, E1–E6, absence of real SMS integration outside this codebase, or the full 60-second visibility target. The default 2°C–8°C range is an assumption for the prototype, not a numerical threshold set by the exam.

Continue to use only synthetic data. Retain the user's local raw evidence for examiner verification; no secret credentials or real SMS contact details should be committed. Significant AI-assisted code/documentation must be declared in the M3 submission.
