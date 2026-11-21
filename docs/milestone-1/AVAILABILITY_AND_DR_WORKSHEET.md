# M1 availability and recovery calculation — auditable design worksheet

**Purpose:** provide the mathematical ingestion-availability estimate required by M1. All reliability probabilities are **Assumed illustrative values, not measured uptime or vendor SLAs**. Full-system recovery under a failure is not guaranteed by multiplication alone.

## Given targets and calculated downtime budgets

- **Given** ingestion availability ≥99.95%. **Calculated** annual downtime: (1−0.9995) × 365 × 24 × 60 = **262.8 minutes ≈4.38 hours**.
- **Given** read/dashboard API ≥99.9%. **Calculated** annual downtime: (1−0.999) × 525,600 = **525.6 minutes ≈8.76 hours**.
- **Given** single node or zone RPO=0 on acknowledged records, RTO≤30 min; region outage RPO≤5 min and RTO≤4 h, **design-only**.
- These figures apply to an idealised **production multi-zone system**; the MacBook/Docker prototype is a common physical failure domain.

## Illustrative quorum estimate

For a three-voter replicated *consensus group* requiring any two members, and **Assumed** independent per-voter availability `a=0.995`:

```text
A_quorum = C(3,2)×a²×(1−a) + a³
         = 3×a² − 2×a³
         = 0.99992525  = 99.992525%  (Calculated)
```

**Critical limitation:** 3 containers sharing one Mac host are **not independent**. Nor is CouchDB's document-consistency model the same as an arbitrary Raft group. This formula is a modelling illustration only, requiring validation against the selected broker/database protocols.

## Illustrative ingestion-path series model

Since the API returns success **after a durable broker confirmation**, the minimal critical ACK path is an ingress/API tier, the durable broker quorum and network access. The downstream operational DB is necessary for eventual visibility and reconciliation but is **not** on this specific immediate-ACK success path; prolonged DB unavailability can still fill the broker and make the path unavailable.

**Assumed** independent tier availabilities: ingress/API `A_API=0.99995`; broker quorum `A_B=0.99992525`; network/front-door `A_N=0.9999`.

```text
A_ingest = A_API × A_B × A_N
         = 0.99995 × 0.99992525 × 0.9999
         = 0.9997752662 = 99.97752662%  (Calculated)
```

**Calculated** annual equivalent downtime under these **Assumed** conditions is `(1 − 0.9997752662) × 525,600 ≈ 118.13 minutes/year`, below the **Given** 262.8-minute ingestion downtime budget. **This does not demonstrate the actual 99.95% service-level objective**, because the assumptions are unverified and fault dependencies are correlated; prolonged failure and resource saturation could dominate real uptime.

Independent failure-domain deployment across three AZs is therefore a necessary *design intention*, not proof. Include LB, DNS, identity, shared storage, network paths, disk exhaustion, rolling restart and deployment mistakes in the final risk/availability argument. Reject unsafe writes when quorum is lost rather than preserve apparent availability by accepting conflicting records.

## Recovery path / design conditions

1. **Detect:** health probes, disk reserve, queue lag, failed publisher confirmations, broker/DB follower health, quorum and leader changes, API read/write p95.
2. **Tolerate:** route API requests to healthy zones; only ACK on confirmed replica durability; backpressure and retry unchanged client UUIDs. For a partition, safely unavailable writes must **not** receive success responses.
3. **Recover (RTO ≤30 min target):** restore connectivity/replacement replica, bring membership healthy, drain durable queue, restore read summaries to ≤60 s freshness and verify clients/read paths. Measure *total* time; no real RTO measurement yet.
4. **Planned maintenance:** one-at-a-time roll with quorum/catch-up checks, fallback rollback and stable ingress.
5. **Region DR design:** asynchronously ship a committed event stream/journal to a separately deployed region with monitored replication delay *less than five minutes*, store independent recoverable backups/snapshots, promote secondary through documented DNS/ingress/DB/schema/key configuration, then drain replay and verify IDs; **failure to bound log lag makes RPO≤5 min unsupported**. Region RTO≤4 h remains a runbook goal, not tested.

## Source and model notes

- Given targets and tolerance: UCU DSC3219 2026 Examination [1].
- Three-voter consensus concepts: Ongaro and Ousterhout [2]. Do **not** infer all DB candidates implement Raft.
- Replicated RabbitMQ streams and publisher confirm behavior are documented for a **candidate** technology [3].
- Physical AZ separation rationale: AWS EC2 Regions and Zones [4].
- No source provides the assumed 0.995, 0.99995, or 0.9999 values. **These are transparent sensitivity-model inputs only.**

**Open technical gates:** approve one broker/DB and exact replication settings; demonstrate local node failure recovery; verify journal persistence/retention and DB-reconciliation correctness; price a real multi-AZ production design for M2.
