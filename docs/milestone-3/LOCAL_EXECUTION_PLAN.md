# Local MacBook + Docker Compose — examination implementation plan

> **Current plan** following ADR-003. Not an assertion that the prototype is already implemented, that the computer meets the default 4-core specification, or that experiments passed. AWS_EXECUTION_PLAN.md is historical/superseded.

## Logical topology, same physical Mac

```mermaid
flowchart TD
    A["GitHub repository (agume)"] --> M["MacBook / Docker Desktop"]
    M --> C["Docker Compose"]
    C --> B[">=2 separately stoppable replicated brokers; >=3 logical partitions"]
    C --> D[">=3 replicated distributed database nodes"]
    C --> P["Ingestion API + processor + rejects"]
    C --> R["Read API + roles / audit + cache + dashboard"]
    C --> T["Synthetic data, metrics, test and reconciliation scripts"]
    P --> B
    B --> P
    P --> D
    D --> R
```

This is *logical* redundancy only: a whole Mac power/host failure stops all replicas. Multi-zone/region protection remains a **production design in M1**, not a local prototype result.

## Host inspection baseline (2026-11-20)

Student measurements: **2 physical cores, 4 logical CPUs, 16 GB host RAM reported, Docker CPUs=4 and Docker RAM=8,221,085,696 bytes (~7.66 GiB)**. Docker Engine 27.4.0; Compose v2.31.0-desktop.2. **Not yet proven** to support the full replicated cluster. See [LOCAL_RESOURCE_BASELINE](LOCAL_RESOURCE_BASELINE.md).

## Stage 0 — check feasibility before selecting technologies

Run in the Mac terminal, retaining results as environment evidence (no secrets):

```bash
sysctl -n hw.physicalcpu
sysctl -n hw.logicalcpu
sysctl -n hw.memsize
sw_vers
df -h /
docker --version
docker compose version
docker info --format 'DockerCPUs={{.NCPU}} DockerMemoryBytes={{.MemTotal}}'
```

Inspect Docker Desktop → Settings → Resources (CPU, memory, swap and disk). Account for RAM needed by macOS and the effect of CPU contention. Docker's stated compatibility requirements for the installed macOS must be checked before upgrading.

Do NOT install six or more heavy services without confirming adequate measured idle resource usage. Do NOT reduce below the mandatory broker/database node counts.

## Stage 1 — evaluate the stack in M2

- **Broker:** compare Kafka, Redpanda or a documented equivalent that actually supports >=3 logical partitions and >=2 replicated stoppable nodes; verify version, effective durable replication, crash/recovery behavior, memory usage and licensing. A single queue with multiple consumer groups does not by itself prove the Annex A partition requirement.
- **Operational database:** compare CockroachDB with at least one distributed alternative including licensing/grace-period constraints, 3-node replication, distributed partitioning, transaction scope and exact conflict semantics. Do not choose a single database with just backup files.
- **Monitoring:** choose basic low-overhead measurements for producer ACK latency, read latency, queue lag, throughput, errors, memory and CPU.
- **Proof gate:** record peak idle memory/CPU and a broker/DB-node stop test before layering in full traffic.

## Stage 2 — reproducible functional prototype

- One Compose start command, README, pinned component versions and clean volume setup.
- 3 logical partitions and replicated brokers independently stoppable. Acknowledge **only after the defined durable commit for every accepted batch record**.
- At-least-once processor, DLQ/rejections, stable `record_id`, logical dose uniqueness and version-controlled concurrent edits.
- 3-node replicated DB with verified range/partition placement and an explicit read consistency choice.
- Isolated sensor queue/consumers, temperature checks, **mock** SMS log (never actual SMS).
- Two enforced read roles plus read audit; pre-aggregated district summaries and dashboard.
- Annex B synthetic generator (no real patient, caregiver or facility data).
- Git tag `m3-prototype` on paper's Day 7; <=5-minute demo; independent CONTRIBUTIONS and THIRD_PARTY records.

## Stage 3 — load and failure evidence on this hardware

| Test | Required local evidence / procedure |
|---|---|
| k | Choose from {20,10,5,2,1}. Initial working hypothesis k=20; justify measured limitations and report actual specs |
| E1 | 611/k vaccine records/s; 53/k sensor readings/s, 10 minutes repeated **three** times; p50/p95/p99 and resource use |
| E2 | 5-minute ramp, 15-minute plateau at 815/k, 10-minute decay (total 1.1m/k); 2× then 3× steps for up to five minutes each |
| E3 | **200** concurrent virtual dashboard users, 70% hot and 30% facility-level reads, while E1 continues |
| E4 | At least three published faults including **F1 or F5**, record detection/recovery and reconciliation |
| E5 | Rolling component restart under E1 load for 10 minutes |
| E6 | Replay 3% of batches once, one 500-record batch three times; 100 concurrent edits and verified final conflict states |
| Annex C | Sent/ACK logs, database IDs after queue lag zero, Lost=0/Phantom=0/logical duplicates=0 |
| D1 | **20** ACK-then-hard-kill/restart trials for the handling node, verify persistence |
| Supervised | Examiner's 20-minute session: cold start, 3-minute baseline, drawn fault, recover, reconcile; **no AI tools** |

Do not interpret low aggregate throughput or simulated container failover as evidence of availability-zone fault tolerance. Explain host CPU throttling and memory contention in measured results and scaling assumptions.

## Stage 4 — local cleanup after panel

**Do not execute now.** After the panel, and only after preserving required submitted evidence:

1. Identify generated datasets, sent/ACK logs, exports, caches, DB volumes, bind mounts, archive copies and test containers specific to this project.
2. In the **correct project's Compose directory**, inspect target services/volumes, then use `docker compose down --volumes` to remove Compose-managed resources. **This destroys project DB data**, but does not necessarily remove bind-mounted directories, exports, images, or other copies.
3. Remove remaining synthetic datasets and project-specific resources deliberately (never indiscriminately prune other projects).
4. Verify no project-specific cloud resources were created; if any, remove them also.
5. Submit signed deletion declaration **within 7 days after panel**. Preserve only documents/code/evidence permitted by the examiner until grading/review requirements finish.

## Checkpoints

- [ ] Actual examination Day 1 and personal session verified
- [ ] Computer and Docker resource survey recorded
- [ ] Broker/DB decision comparison and citations reviewed
- [ ] Full required logical cluster starts with measured acceptable resource use
- [ ] All mandatory tests executed, no exceptions hidden
- [ ] Cleanup and declaration completed after the panel

**AI-assisted working draft** — student must verify the plan, justify chosen substitutions and document significant AI use.
