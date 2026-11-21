# Milestone 2 — Post-failover message identity verification

**Test date:** 21 November 2026.  
**Environment:** Local MacBook / Docker Compose `nidh-m2-rabbitmq`, RabbitMQ 4.3.8, Pika 1.5.0.  
**Evidence basis:** Student-provided terminal output from `python verify_record_ids.py`, after the earlier graceful `rmq1` stop and restart. Student's local Git-ignored raw evidence files were not directly uploaded for independent inspection; the outcome below reports what the script printed.

## Measured post-failover reconciliation

| Item | Student-observed result | Interpretation |
|---|---|---|
| Source publisher confirmations | 60 of 60 positive calls from prior smoke test | Publisher baseline passed |
| Distinct confirmed UUIDs in evidence | 60 | Baseline set |
| Messages inspected in p0 | 23 | Fetched and requeued |
| Messages inspected in p1 | 20 | Fetched and requeued |
| Messages inspected in p2 | 18 | Fetched and requeued |
| **Total inspected** | **61** | 60 current-batch plus 1 additional prior message |
| Confirmed UUIDs missing | **0** | All 60 baseline UUIDs found |
| Unexpected UUIDs beyond baseline | **1** | Consistent with earlier partially executed publish; its provenance not independently verified |
| Duplicate UUIDs in snapshot | **0** | No duplicate IDs observed |
| Ready messages after inspection | p0=23; p1=20; p2=18 | Same counts restored |
| Script output | **PASS** | Message-ID reconciliation after **graceful** broker failure and recovery |

The diagnostic used `ack_requeue_true` via RabbitMQ management API. This requeues fetched messages (rather than acknowledging deletion), but may change order/delivery metadata; it is acceptable here only because these are synthetic test messages and there are no active consumers.

## Student's local evidence paths (Git-ignored)

- `evidence/raw/m2-rabbitmq/publisher_confirm_1795286811.json`
- `evidence/raw/m2-rabbitmq/post_failover_uuid_verification.json`

Preserve these files on the MacBook for exam evidence and follow-up comparisons. Neither file is currently in the GitHub repository.

## Final verdict and limits

**PASS:** 60 distinct acknowledged UUIDs recovered exactly once across the three queues following a graceful failure and full recovery, with an additional known-at-count-level prior message and no observed ID loss. This is a much stronger check than queue counts alone.

**NOT YET TESTED:** Abrupt SIGKILL, publish during failover, application-level retries and consumption, exactly-once logical-dose persistence, concurrent-edit resolution, database reconciliation, Annex C D1 20-run durability, throughput and tail latency, or loss of the single host.

**Next task:** One controlled, reversible abrupt leader-container SIGKILL. Inspect survivor elections and queue counts, restart the container, then repeat `python verify_record_ids.py`. **Do not conflate one such test with Annex C's repeated test requirement.**
