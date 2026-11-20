# Ingestion availability and recovery — calculated design worksheet (DRAFT)

> **Important:** This is a worked demonstration of the required mathematical method, **not a verified production availability guarantee**. All component probabilities below are **Assumed**; no empirical MTBF, MTTR or AWS service-level figures have been supplied. Distinguish formal prototype test results later.

## Availability targets from Part A

- **Given:** Ingestion availability target 99.95%; dashboard/API target 99.9%.
- **Calculated:** Annual ingestion downtime budget = (1 − 0.9995) × 365 × 24 × 60 = **262.8 minutes/year** (4.38 hours).
- **Calculated:** Annual dashboard/API downtime budget = (1 − 0.999) × 525,600 = **525.6 minutes/year** (8.76 hours).
- **Given:** Single node or zone failure: acknowledged-record RPO=0 and fully recovered service RTO <=30 min. Acknowledged records only; not a simultaneous multi-node guarantee.
- **Given:** Full region outage design-only target: RPO <=5 min; RTO <=4 h.

## Availability estimate illustrative method

Model a critical ingress path as independently available subsystems: **load balancer/API tier**, **replicated durable broker**, **quorum metadata/coordination**, and **regional network/access**. A simplistic series approximation is

```
A_ingest ≈ A_frontend × A_broker × A_coordination × A_network
```

**Assumed for demonstration ONLY:** A_frontend=0.99995, A_broker=0.9999, A_coordination=0.9999, A_network=0.9999.  
**Calculated:** A_ingest≈0.99965004 = **99.9650%**, which numerically exceeds 99.95%. **This does not establish** the target because these probabilities are hypothetical; subsystem failures are often correlated, network faults can affect multiple paths, and physical availability zones plus shared dependencies require fault-tree modelling.

### Illustrative quorum calculation

For a 3-member consensus group that needs any 2 nodes, if independent member availability is **Assumed** a=0.995, then:

```
A_quorum = C(3,2) a²(1-a) + a³ = 3a² - 2a³
          = 0.99992525 (Calculated; 99.992525%)
```

This assumes independent node faults and ignores shared networking, power, leader election duration, software defects, maintenance and unavailability during recovery. Three containers on one EC2 do **not** satisfy the independence assumption: loss of that one host takes down the entire cluster. This formula applies conceptually only where independent failure domains and actual quorum replication exist.

## Required final M1 deployment/resilience reasoning

1. Design the **production** deployment with quorum members across three separate Availability Zones, independent network/compute/persistent volumes, and multi-zone API ingress.
2. State exact acknowledgement point: **whole accepted batch durably committed to replicated stream**, with uncertain/partial results never acknowledged as all-success. Database persistence follows and Annex C reconciliation checks DB only after queue drain.
3. Explicit **detection:** health checks, follower heartbeats, quorum/leader election, broker ISR alarms, DB health, queue lag and disk capacity warnings.
4. **Single-zone RPO=0 target:** only acknowledged records protected by cross-AZ durable replicas and valid write quorum. Reconfiguration may cause short unavailability, measured by errors/recovery duration; not guaranteed by this sheet.
5. **Single-fault RTO<=30 min:** a credible runbook for failover, affected-component restart, backlog drain, index/cache catch-up and health restoration; estimate and then measure components separately where possible.
6. **Region RPO<=5 min / RTO<=4h design-only:** continuous backups + cross-region copy (with a bounded replication or log-shipping lag and known recovery points), tested restore plans in production but **not prototype-tested** by paper. Backups alone with unspecified frequency cannot justify five-minute RPO.
7. **Planned maintenance:** rolling upgrades with pre-checks, quorum preserved, balanced replicas and maintained ingestion; no rolling one-at-a-time restart can keep quorum if multiple members are unavailable.
8. **Disk failure:** alerts, provisioned reserve disk, short-term buffering and validated restore; a replicated service can still fail if shared host storage fills.

## Evidence and references required before submission

- Verify production zone failure assumptions and actual managed/VM components (official AWS EC2/AZ sources; indexed in reference register).
- Verify selected broker producer/ISR durability behavior and DB transaction/quorum settings from *specific versions* of vendor docs.
- Add a documented availability model with realistic **Assumed** source-supported MTBF/MTTR or component reliability; do not present hypothetical numerical assumptions as measured service levels.
- Annotate the deployment diagram with replication, leader/majority rule, cross-zone durability and single-host prototype limitation.
- State exactly which full recovery functions RTO includes (ingestion, queue processing, DB/read freshness).

**AI assistance:** Worked example generated for student understanding; conclusions and submitted values must be independently reviewed and justified by student.
