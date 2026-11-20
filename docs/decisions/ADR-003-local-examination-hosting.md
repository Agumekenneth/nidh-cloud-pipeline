# ADR-003 — Local Docker examination prototype (replaces earlier AWS execution choice)

**Status:** Accepted in principle by student (2026-11-20); hardware feasibility and chosen stack **not yet validated**.  
**Branch:** `agume`.  
**Supersedes:** ADR-001's *primary AWS EC2 prototype* direction. Preserve ADR-001 for historical traceability; its prior acceptance is no longer current.  
**Authority:** UCU DSC3219 Advent 2026 examination, Part C §C3 and Annex A §A1–A3, Annexes B–C.

## Decision

Run the NIDH examination prototype on the student's **local MacBook Pro, using Docker Compose**. Retain AWS as an optional, separately approved fallback only if objectively necessary; **do not create cloud resources for this revised plan**. Retain a separately reasoned *production* multi-Availability-Zone architecture in the Milestone 1 design.

## Evidence / constraints

- **Exam requirement (Given):** Annex A standard test host is one machine/VM with at least 4 CPU cores, 16 GB RAM, 40 GB free disk. Students with smaller hardware may use lighter approved substitutes, lab facilities, or a larger permitted scale divisor; record substitutions and actual machine specifications.
- **Student-reported (Not independently measured):** 2.5 GHz dual-core Intel Core i7, 16 GB LPDDR3 RAM, >200 GB disk free. CPU is below the four-physical-core reference; whether Docker reports four logical CPUs and how much usable memory the environment provides must be inspected.
- **Docker Docs:** Docker Desktop settings permit configuring VM CPU, memory and disk resources (SRC-11). The machine's total 16 GB is **not** Docker's guaranteed usable RAM.
- **Comparison:** Local Docker avoids AWS compute charges and internet dependence for the supervised session, provides straightforward one-command reproducibility, and supports separately stoppable containers. Disadvantages: CPU/memory contention, host-level single point of failure, and possible reduced headroom for formal E1–E6 testing.
- **AWS EC2 alternative:** Offers more CPU/RAM but adds costs, network and remote-session risk. It is no longer the planned primary deployment.

## Explicit constraints we will NOT waive

1. Broker/queue: **>=3 logical partitions** and **>=2 independently stoppable replicated nodes** (or a qualifying documented managed service). Prefer enough voters to maintain quorum after one failure, but final technology is a Milestone 2 decision.
2. Operational database: **>=3 replicated DB nodes** with actual verified replication, partitioning and stated consistency settings. Three processes alone are not evidence that every required data range/partition has replicated copies.
3. Synthetic vaccination and sensor event generation, separated traffic streams, ingestion with a justified **durable ACK**, processing, rejection store, district read path, dashboard and monitoring.
4. Enforced two read roles, read audit, mock SMS only, safe credentials and documented TLS/at-rest protection.
5. E1–E6 exactly per Annex A and Annex C: three E1 repetitions, E3 **200 concurrent virtual users** even at k=20, >=3 E4 faults including F1 or F5, 100 concurrent conflicts, batch replay and **20 D1 ACK-then-kill tests**.
6. Report actual hardware and mark each numerical claim **Measured**, **Calculated**, or **Assumed**. Local performance must not be described as national performance.
7. **Design**, not local proof, of production single-zone RPO=0/RTO<=30 min, regional RPO<=5 min/RTO<=4 h, and mathematically justified availability.

## Proposed workload and resource strategy

- Initial **k=20** (Assumed until measured and justified). For E1: 611/20 ≈ 30.55 vaccine records/s and 53/20 ≈ 2.65 sensor events/s; 10 minutes each, repeat three times. For E2 peak 815/20 ≈ 40.75 vaccine records/s. The prescribed burst shape and totals, E3 concurrency and stress/fault work stay mandatory.
- Select the least-resource-heavy valid broker and 3-node database from the M2 technology comparisons. No decision is approved just because a demo launches; verify **actual quorum, retention, replicated data, consistency, licence and stable memory usage**.
- Start each cluster independently before starting the full stack, monitor `docker stats`, activity monitor and host memory pressure, record cold-start time and disk footprint.
- Tune Docker Desktop resource allocation conservatively while leaving RAM for macOS; **do not assume a specified RAM allocation is universally suitable**.
- Avoid unnecessary observability infrastructure, elaborate UI or additional services if a lightweight metric endpoint and dashboard satisfy the exam.
- If a necessary test fails because of resource exhaustion, record evidence and the observed limitation. Revisit an Annex A substitute or lab environment before proposing AWS; do **not** silently omit required nodes or tests.

## Fault model limitation

Three containers on one MacBook are *logical replicas* sharing CPU, memory, OS power and disk. We can demonstrate failure of one container (broker or DB), processor crash and selected network isolation; we **cannot claim** a physical machine failure or Availability Zone failure leaves service available. Production design must separate replicas across independent zones or sites.

## Cleanup / deletion decision

The student intends to remove the local test installation after the examination. **Annex B requires deleting generated datasets, DB volumes, containers and any cloud resources within seven days after the panel, and submitting a signed deletion declaration.** Preserve required submitted evidence and source-code materials until assessment procedures allow disposal. Do not delete the repository/report before all marking and possible review processes finish; deleting the *entire project* is optional and distinct from the compulsory deletion of synthetic test data.

`docker compose down --volumes` removes Compose-managed volumes and their test databases; it is **destructive**, must be run **only after** collecting/retaining permitted evidence and **after the panel**, and does not remove unrelated bind-mounted files, scripts or off-machine copies. See SRC-12.

## Acceptance checks and ownership

- [ ] Verify installed Docker version/compatibility, physical/logical CPU, Mac OS, Docker VM CPU/RAM, disk free.
- [ ] Verify full replicated cluster idle resource use and 3 logical broker partitions.
- [ ] Validate single-command cold start and all Annex A/C tests at chosen k.
- [ ] Obtain student's verified comparisons, IEEE citations and AI declarations in each submission.
- [ ] Complete/post-evidence deletion and signed declaration in allotted time.

**AI-use:** ChatGPT drafted this revision. Student must review and independently justify the hosting decision in the assessed report; no AI during supervised test or panel.

## Primary sources

- UCU DSC3219 2026 examination paper, Part C §C3 and Annex A/B/C (course primary source).
- [SRC-11] Docker, “Change your Docker Desktop settings.” https://docs.docker.com/desktop/settings-and-maintenance/settings/
- [SRC-12] Docker, “docker compose down.” https://docs.docker.com/reference/cli/docker/compose/down/
