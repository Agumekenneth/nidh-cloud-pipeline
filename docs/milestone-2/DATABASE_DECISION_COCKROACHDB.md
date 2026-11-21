# M2 database decision correction — CockroachDB is primary

**Date:** 21 November 2026.  
**Decision status:** CockroachDB is the **preferred operational database for feasibility testing**, not yet a final empirically qualified M2 selection. Apache CouchDB is retained solely as an alternative comparator. The three CouchDB containers were started, but no replicated CouchDB cluster was configured or benchmarked.

## Why this correction

The student expected CockroachDB. Advancing a CouchDB pilot before confirming that selection was a process error. CockroachDB's distributed SQL, **atomic multi-row transactions**, SQL uniqueness constraints, and configurable SERIALIZABLE isolation are a more direct fit for:

1. Distinct `record_id` UUID receipts for all accepted events;
2. At-most-one canonical vaccination per `(child_id, vaccine_code, dose_no)`;
3. Atomic recording of receipt outcome and canonical vaccination state;
4. Controlled transactional retries for concurrent updates.

Example intended schema design (subject to final data-model review): `submission_receipts(record_id UUID PRIMARY KEY, logical_key, outcome, ...)`, `vaccinations(..., UNIQUE(child_id,vaccine_code,dose_no))`, written/linked within SQL transactions. A rejected duplicate receipt is still retained and accounted for by UUID in Annex C, without creating another canonical dose. Network/publisher acknowledgment must not be conflated with DB commit.

## Why CockroachDB is not yet a final choice

- **Licensing:** Modern multi-node CockroachDB self-hosted installations are governed by the CockroachDB Software License. The vendor documents a **7-day no-key grace period** for clusters, after which unlicensed deployments are **throttled to five concurrent open SQL transactions**. Cockroach Labs specifically encourages non-commercial academic researchers to obtain an **Enterprise Free license** (subject to eligibility and telemetry conditions). It is not correct to describe the modern version as freely open source with no registration or license consideration. Source: https://www.cockroachlabs.com/docs/stable/licensing-faqs.
- **Resources:** The student's Mac has 2 physical cores/4 logical threads and a Docker VM with ~7.66 GiB assigned RAM. Actual three-node CockroachDB idle/load RAM use must be measured *alongside* RabbitMQ's three brokers, without silently dropping replica counts. Production recommendations are much higher than local exam feasibility budgets. No benchmark is yet available.
- **Operational complexity:** SQL transaction retry behavior, leaseholder movement, network partitions, and genuine 3-way range replication must be verified on the chosen pinned version.
- **Security:** local insecure HTTP/SQL modes, if used for first boot only, must be explicitly documented as *non-production*, synthetic data only, localhost-only host port mappings, with TLS/RBAC/security architecture for the production design.
- **Cost:** product licensing in the production $8,000/month gross cost ceiling needs an explicit assumption/qualification; academic local free eligibility cannot be generalized to a national government service.

## Comparison

| Criterion | CockroachDB | CouchDB |
|---|---|---|
| Multi-document/multi-row ACID | Supported, distributed SQL transactions | Not equivalent; atomicity typically document-scoped |
| Enforce canonical dose uniqueness | SQL `UNIQUE` constraint | Application-specific deterministic IDs and conflict handling |
| Concurrency / edits | Serializable transactions and retry errors; must handle retries | MVCC/revision conflicts; application conflict resolution |
| Replicas | Replicated Raft ranges, 3 voters must be measured | Sharded/replicated documents, quorum needs validation |
| Local resource cost | Unknown until measured; may be heavy | Unknown until measured |
| Modern licensing | License-key/eligibility/telemetry requirements for multi-node beyond 7 days | Apache 2.0 |

## Immediate safe handover

CouchDB Compose project was started but has not been clustered. From `experiments/m2-couchdb`:

```bash
docker compose stop
```

This **stops only `nidh-m2-couchdb` containers** and retains all its named volumes. Do not prune volumes or stop the RabbitMQ experiment. Next is a separate CockroachDB 3-node startup/resource pilot, with an explicitly pinned image and license gating, before any final database selection.

## Primary sources

- Cockroach Labs, “Licensing FAQs,” https://www.cockroachlabs.com/docs/stable/licensing-faqs.
- Cockroach Labs, “Developer Basics,” https://www.cockroachlabs.com/docs/stable/developer-basics.html.
- Cockroach Labs, “Deploy a Local Cluster from Binary (Insecure),” https://www.cockroachlabs.com/docs/stable/start-a-local-cluster.html.
- Cockroach Labs, “Community License Agreement,” https://www.cockroachlabs.com/cockroachdb-community-license/.
