> **SUPERSEDED by [LOCAL_EXECUTION_PLAN.md](LOCAL_EXECUTION_PLAN.md) and [ADR-003](../decisions/ADR-003-local-examination-hosting.md). For reference only; do not launch AWS infrastructure based on this document.**

# AWS EC2 + Docker Compose — implementation readiness plan

> **PLANNING ONLY.** No AWS resources have been created or inspected from this repository, and no prototype services have been built, deployed or benchmarked. This document is for the individual's exam-reproducibility workflow. See ADR-001.

## Deployment sketch

```mermaid
flowchart TD
  G["GitHub branch: agume"] --> CI["Reproducible checkout & configs"]
  CI --> VM["EC2 Linux VM — selected after credit and capacity check"]
  VM --> C["Docker Compose"]
  subgraph DC["Same VM: independent containers / logical nodes"]
    B["Broker quorum / replicated service nodes; >=3 logical partitions"]
    DB["Distributed DB: >=3 nodes; explicit shard/consistency design"]
    I["Ingestion API + batch/durable ACK"]
    P["Validation/dedup/processing + reject store + mock SMS"]
    R["Read API + RBAC + cache + dashboard"]
    M["Synthetic generators, monitoring and load tests"]
  end
  C --> B & DB & I & P & R & M
  I --> B --> P --> DB --> R
```

**Not shown:** production AZ placement and remote regional DR; these are M1 design obligations, not delivered by this one-host topology.

## Stage 0 — before any provisioned AWS charge

- Check actual account remaining credits and expiry, EC2 eligibility and active quotas.
- Choose a Region **with source-backed costs and acceptable data-hosting rationale**; prior practical familiarity with a Region is not sufficient for production legal suitability.
- Confirm exact price for proposed instance using AWS Pricing Calculator; record date, Region, OS, hours/month, EBS throughput/storage, IPv4, data transfer, CloudWatch.
- Set AWS budget alerts **and** review billing regularly (alerts are delayed, not guaranteed caps). Set a human-approved spend ceiling, not just the exam's hypothetical USD 8,000/month infrastructure cap.
- Limit SSH to trusted addresses, restrict public inbound services, keep DB/broker ports private, use no hardcoded AWS keys, require IAM least privilege.
- Decide EBS encryption, backup/restore practices and safe cleanup. Do **not** store personal health records.
- Confirm availability for the examiner's supervised session and a reliable backup plan.

## Stage 1 — minimal clean machine validation

- Verify OS, `nproc`, `free -h`, `df -h`, `docker version`, `docker compose version`.
- Check system clock and NTP, Docker disk allocation, filesystem free space.
- Capture versions and environment description in test evidence.
- Create only example env settings and mock credentials; never real clinical data or SMS.

## Stage 2 — cluster and ingestion backbone

- Compare/select technologies in M2 **before final installation**: broker alternatives, operational datastore alternatives, cache, metrics/security.
- Bring up broker cluster, confirm >=3 logical partitions and >=2 replicated independently stoppable broker members, and verify failover.
- Bring up >=3 DB nodes, record replication, partitioning and consistency settings; measure idle resource consumption.
- Implement batch ingestion, per-record UUID and retry semantics; **success only after exact demonstrated durability point**.
- Build consumer that processes at least once, rejects invalid rows, handles idempotency and logical dose uniqueness, documents conflict resolution.

## Stage 3 — visible end-to-end prototype

- Enforce two read roles and read audit; maintain cache/pre-aggregated district views.
- Add sensor isolation, temperature alerts and **mock SMS only**.
- Add synthetic generator with Annex B schemas, load metrics, error count, queue lag, p50/p95/p99 latency.
- Add `README` with one reproducible start command and <=5-minute demo plan.
- Record independent student contributions and third-party licences; disclose AI help.
- Freeze and label working submission at Git tag `m3-prototype` on the actual Moodle Day 7.

## Stage 4 — Annex A/C testing and supervised rehearsal

| Evidence | Procedure / proof gate |
|---|---|
| E1 | 611/k vaccination records/s and 53/k sensor readings/s for 10 minutes, repeat 3 times; resource use and latency percentiles |
| E2 | 5-minute ramp, 15-minute peak (815/k), 10-minute decay; total 1.1m/k; step-stress 2x then 3x peak for up to 5 minutes each |
| E3 | 200 virtual dashboard users for 10 minutes; 70% hot queries and 30% facility-level while E1 continues |
| E4 | >=3 published faults including F1 or F5; each has steady phase, fault and recovery measurement |
| E5 | Rolling restart under E1 10-minute load; report failed and acknowledged requests |
| E6 | Replay 3% batches; >=100 concurrently edited child records; one 500-record batch replayed 3 times |
| D1 | At least **20** ACK-then-hard-kill trials, restart, drain and check acknowledged records |
| Annex C | Sent/ACK logs; after draining, calculate lost, phantom, duplicate logical vaccinations; test conflict outcome |

Choose `k` from {20,10,5,2,1}; initial preference k=20 **subject to measured feasibility**, not an excuse to skip required node counts. Label all observations Measured, Calculated or Assumed.

## Stage 5 — shutdown, evidence retention and deletion

- Stop billable EC2 compute when not testing; EBS and other services may continue billing.
- Preserve only permitted non-sensitive scripts, commands, aggregate evidence and required submissions.
- Delete synthetic datasets, local/remote DB volumes and containers and cloud resources within seven days after the panel; submit signed declaration.
- Confirm no orphaned EBS volumes, snapshots, public IP services or other resources generating cost.

## Student sign-off fields

- Selected instance type and Region: **pending**
- Credits/eligibility/expiry confirmed: **pending**
- Pricing model reviewed: **pending**
- Moodle Day 1 and examiner session: **pending**
- Distributed stack and its documentation/licensing: **pending**
- Experiment scale divisor: **pending measurements**
- Formal testing and results: **not started**
