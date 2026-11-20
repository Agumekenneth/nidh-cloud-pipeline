# M1 capacity worksheet — auditable arithmetic

> Preliminary arithmetic from Part A (given/derived), **NOT measured performance**. The final M1 submission must compress this to **no more than one page**, showing the student's own assumptions and calculations. Distinguish decimal KB/MB from binary KiB/MiB.

| Quantity | Status | Working | Result |
|---|---|---|---|
| Vaccination records/day, normal | **Given** | Part A | 500,000/day |
| Vaccination rate, average | **Calculated** | 500,000 / 86,400 | 5.787 /s (approx. 6/s) |
| Sensor readings/day | **Calculated** | 3,200 x 1/min x 1,440 min/day | 4,608,000/day |
| Sensor rate | **Calculated** | 4,608,000 / 86,400 | 53.333 /s |
| Normal vaccine raw payload | **Calculated** | 500,000 x 1,000 B | 500 MB/day |
| Sensor raw payload | **Calculated** | 4,608,000 x 120 B | 552.96 MB/day |
| Combined raw nominal daily payload | **Calculated** | 500 MB + 552.96 MB | 1,052.96 MB/day (before metadata, indexes, replicas, logs) |
| Burst batch-record count | **Calculated** | 2,240 tablets x 500 | 1,120,000 (Part A rounds to ~1.1m) |
| Burst overall mean (Part A rounded) | **Calculated** | 1,100,000 / 1,800 s | 611.11 records/s |
| Burst plateau rate | **Given approximation** | Part A | 815 records/s for 15 minutes |
| Peak record payload | **Calculated** | 815 x 1,000 B/s | 815 KB/s nominal, excluding broker/DB overhead |
| k=10 E1 test rate | **Calculated** | 611 / 10 | ~61.1 records/s |
| k=20 E1 test rate | **Calculated** | 611 / 20 | ~30.55 records/s |

**Critical consistency caveat:** The Part A burst count is rounded. A linear 5-minute 0-to-peak ramp, 15-minute fixed plateau, and 10-minute peak-to-zero ramp at 815/s would yield about **977,?** records; the aggregate and exact profile need to be reconciled explicitly with Annex A, not silently equated. Exact generator rates must follow the examiner's intended test specification or be labelled with an explained assumption.

## Student-completed assumptions required for final sizing

- Retention horizon: ______ days/months; dataset/message retention policies: ______.
- Replication factors: broker ______; DB ______; backups ______.
- Secondary indexes, transaction logs, metadata, compression factors: ______.
- Regional backup and recovery mechanics: ______.
- Disk headroom: ______%; usable storage/node: ______.
- Availability model: dependency graph and per-component assumed uptime/MTTR: ______.
- Design cost total (from verified dated M2 vendor unit prices): ______ USD/month.
- Measured prototype per-node write capacity: **to be collected in M4 only**.

**Do not calculate national node counts from unmeasured local performance or assume linear scalability without explicitly stating its limitations.**
