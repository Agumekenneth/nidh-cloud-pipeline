# Milestone 4 — E2 Campaign Burst and Step-Stress Protocol (pre-execution)

**Course:** DSC3219 Cloud and Distributed Systems, Advent 2026  
**Status:** PLANNED, **not measured**. Derived from examination Annex A §A3.  
**Scale divisor:** `k=20`, same 16 GB shared Mac as E1; all traffic synthetic.

## 1. Exact prescribed profile

| Phase | Duration | k=20 target | Planned volume |
|---|---:|---:|---:|
| Campaign ramp | 5 min | Linear 0 → 815/20 = 40.75 vaccinations/s | ≈ 6,111 |
| Campaign plateau | 15 min | 40.75 vaccinations/s | ≈ 36,667 |
| Campaign decay | 10 min | Linear 40.75 → 0 vaccinations/s | ≈ 12,222 |
| **Campaign** | **30 min** | Same ramp/plateau/decay shape | **55,000 vaccinations exactly** |
| Step-stress 2× | Up to 5 min | **81.50 vaccinations/s** | At most 24,450 |
| Step-stress 3× | Up to 5 min | **122.25 vaccinations/s** | At most 36,675 |

**Numerical rounding note:** The unnormalized ideal 815/k plateau with linear ramps integrates to `40.75 × (150 + 900 + 300) = 55,012.5` vaccination records, while Annex A specifies exactly `1.1 million / 20 = 55,000`. To meet the exact total and reproduce the shape, schedule 55,000 records against the integrated ramp/plateau/decay curve normalized by the factor `55,000/55,012.5 ≈ 0.999773`. Hence the actual normalized campaign plateau is ≈40.7407 records/s, a **0.023%** rounding adjustment from the approximate 40.75/s. Clearly distinguish the nominal Annex plateau from the normalized scheduled plateau.

Annex A does **not** prescribe a concurrent sensor rate specifically for E2. Keep the E2 vaccination burst isolated rather than inventing a mandatory sensor stream; record continuing background traffic if present.

## 2. Safety gates and execution policy

1. Ensure **all four M3 queues are empty before the campaign begins** and record a timestamped queue snapshot. The subsequent 2× and 3× step-stress stages are intended to follow the campaign **without requiring intermediate queue drainage**; preserve inherited backlog and record it at each phase transition. If a safety guard stops the campaign or a stress phase, do not automatically proceed to the next phase. Student's last pre-flight showed zeros for all four queues.
2. Verify all three RabbitMQ voters for M3 quorum queues and all three CockroachDB nodes; ensure vaccination consumers are attached. A live Python PID is insufficient evidence of consumer attachment because E1-R2 lost its consumers.
3. Do not restart Docker, purge queues, delete Docker volumes, or alter the fixed `m3-prototype` tag.
4. Implement a dedicated `E2` generator with **default dry-run**, explicit `--execute`, monotonically scheduled stage deadlines, bounded concurrency, append-only sent/ack logs, unique synthetic child ranges, and a separate evidence directory per phase.
5. Implement and dry-test a read-only **saturation gate** that records observed queue growth, API error rates, timeout/back-pressure behaviour and consumer count, stopping new input on a documented threshold rather than risking the 16 GB host. Stopping at a guard threshold must be labelled a safety stop, **not** automatically called a measured system saturation point.
6. Use existing monitoring JSONL with a longer controlled duration for campaign and step-stress; the existing sampler allows only 900 seconds per call, so extend/segment it before the 1,800-second campaign. Monitoring must cover the full workload, not just its first 15 minutes.
7. Use separate child index ranges and unique vaccination UUIDs (e.g. campaign 400000–454999, 2× 500000–524449, 3× 600000–636674); note that the existing historical synthetic pool is limited to one million child indices. Reruns must use unused ranges.
8. Keep submission and broker ACK separate from SQL persistence. Record phase start/end, rate target, observed achieved count/s, ACK latency p50/p95/p99, HTTP errors, transport errors, sampled queue depth, worker/consumer health, Docker CPU/memory, and end-of-run backlog.
9. After the campaign-plus-stress sequence (or a safety-triggered stop), drain all four M3 queues **before run-scoped reconciliation**; recovery is an outcome, not a reason to discard or purge messages. If a phase stops for safety, preserve partial sent/ACK evidence and reconcile its actual acknowledged UUIDs when safe. Note that the present E1 reconciler expects an E1-style manifest and should **not** be assumed compatible with the E2 evidence format; create and validate an E2-specific run-scoped reconciler before scored execution.
10. Do not claim global Annex C Lost/Phantom=0 or the 20-run hard-kill D1 requirement based on E2.

## 3. Saturation criteria and interpretation

Report the first observed phase/rate where **sustained** backlog rises, p95/p99 latency degrades materially, consumers disconnect, or client requests experience back-pressure/errors. Distinguish:
- **Observed throughput shortfall:** queue depth grows while ingress outpaces DB commits.
- **Client-side saturation:** publisher confirms/timeouts, HTTP errors or bounded in-flight queue prevents achieving commanded rate.
- **Safety stop:** configured limit tripped before a known infrastructure failure.
- **Integrity:** acknowledged IDs checked against committed DB receipts after drain.

An E1 single 30-s net drain of 11.27 vaccinations/s is evidence of a possible downstream bottleneck, not a measured E2 saturation rate. R2 also exhibited consumer detachment and substantial recovery delay. **Do not automatically assume either is the causal limit for E2**.

## 4. Planned evidence and reporting

Use `docs/milestone-4/E1_BASELINE_RESULTS.md` for the measured baseline. E2 evidence should be saved under unique `evidence/raw/m4-e2-*/` paths and left untouched thereafter. Report actual run intervals and whether each stress stage fully completed or stopped early, observed cumulative backlog, recovery duration, and run-scoped reconciliation.

**Reference:** Uganda Christian University, *DSC3219 Cloud and Distributed Systems: Advent 2026 Examination*, Annex A §A3, 2026.

**AI-use disclosure:** ChatGPT helped derive the scale-adjusted campaign shape and design the E2 protocol. Student review and appropriate disclosure are required.
