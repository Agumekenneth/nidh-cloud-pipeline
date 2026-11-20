# Five pilot failures and verification map — working template

> **DRAFT:** Proposed mechanisms, not verified implementation outcomes. Before M1 submission, each row needs a student-reviewed rationale, ownership, a test method and annotated scenario diagrams.

| Pilot failure (Part A) | Detect | Tolerate | Recover | Verify |
|---|---|---|---|---|
| 1. Single DB disk exhaustion and 7-hour outage; maintenance shuts down clinics | Disk saturation alarms, health checks, heartbeat failures | Replica/quorum capacity and independent storage; spare capacity; redundant ingestion; rolling maintenance | Route to healthy leader/quorum, restore replica, expand storage/replace node; validate backups | F1 node kill, E5 rolling restart; measure RTO/error rate; reconcile acknowledged IDs |
| 2. Rack network partition causes split brain; tablet clock drift | Missed heartbeats, consensus election/term changes; server checks clock offset | Disallow unsafe minority writes; monotonic/versioned server decisions; retain raw device_ts | Heal partition, catch up replicas, flag skewed timestamps without erasing evidence | F5 partition or F4 delay; inject ±clock offsets; reconcile conflicting versions |
| 3. Timeout retry storm; sensors block vaccination queue | Queue lag, reject/429 rate, p95/p99, pressure metrics | Isolated traffic classes, bounded worker concurrency, buffer, back-pressure and rate limits | Exponential back-off with jitter; autoscale where justified; drain safely; quarantine poison messages | E2 ramp/plateau/stress; force retries; observe bounded lag, ACK errors, sensor/vaccine isolation |
| 4. Duplicate child doses; simultaneous edits overwrite; hot district overwhelms partition | Idempotency collision metrics, logical dose uniqueness violations, version conflicts, per-shard load | Record-ID idempotence plus unique logical dose and optimistic/serializable conflict strategy; high-cardinality sharding | Deterministic conditional retries/merge or conflict record for adjudication | E6 replay 3% batches, 500-row replay x3, >=100 concurrent edits; 20%-district skew |
| 5. Public summary and analytic reads freeze writes | Read/write latency correlation, slow-query tracing, cache misses, CPU | Read API/cache/materialised summaries, read replicas or separate analytics, query caps/pagination | Throttle/redirect heavy reads, rebuild aggregates, restore normal read service | E3 200 virtual users with 70% hot summary queries and 30% facility-level queries while baseline writes continue |

## E4 fault-menu coverage (Annex A)
- F1: hard-stop one DB node (**at least one of F1 or F5 required**).
- F2: hard-stop one broker node.
- F3: kill processor mid-batch.
- F4: 500 ms delay and 5% packet loss for 2 minutes between processor and DB.
- F5: isolate one DB node for 2 minutes (**at least one of F1 or F5 required**).
- F6: restart ingestion API during burst.

Formal E4: >=3 faults, each 5-minute steady run, fault, and 5-minute recovery observation; collect detection time, recovery time and reconciliation. Supervised examiner may draw *any* published fault, so practice all six.

## Evidence naming conventions
`e4-f1-YYYYMMDD/` -> `commands.txt`, `events.csv`, `latency.csv`, `sent.log`, `ack.log`, `reconciliation.txt`, `system-info.txt`.

These are desired future artifacts, not evidence of tests already executed.
