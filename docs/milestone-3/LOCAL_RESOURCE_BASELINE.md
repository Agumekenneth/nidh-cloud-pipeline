# Local Docker host — first resource baseline (2026-11-20)

**Status:** Student-supplied terminal measurements, NOT independently benchmarked. No examination workload, cluster components or fault test has been run yet. Record the command evidence in the experiment log when actual tests begin.

## Raw command results

| Command | Reported output | Interpretation |
|---|---|---|
| `sysctl -n hw.physicalcpu` | `2` | Two physical processor cores |
| `sysctl -n hw.logicalcpu` | `4` | Four logical processors (Hyper-Threading); this does **not** mean four physical cores |
| `docker --version` | `Docker version 27.4.0, build bde2b89` | Docker CLI installed |
| `docker compose version` | `Docker Compose version v2.31.0-desktop.2` | Compose available |
| `docker info --format 'CPUs={{.NCPU}} Memory={{.MemTotal}}'` | `CPUs=4 Memory=8221085696` | Docker Linux VM sees four logical CPUs and 8,221,085,696 bytes ≈ **7.66 GiB** of RAM |

**Previously reported**, not newly measured: 2.5 GHz dual-core Intel Core i7, 16 GB 2133 MHz LPDDR3, disk reported in subsequent checks as **151 GiB available on the root filesystem** (confirmed with `df -h /`; earlier estimates are superseded).


## Follow-up resource inspection (student terminal output, 2026-11-20)

`docker stats --no-stream` found these unrelated **running** project containers (no NIDH service is running):

| Container | Memory reported | CPU snapshot |
|---|---:|---:|
| `server-mailpit-1` | 35.8 MiB | 0.00% |
| `loyce-dairies-db-db-1` | 44.33 MiB | 0.00% |
| `floci-floci-1` | 165.7 MiB | 1.35% |
| **Total** | **245.83 MiB = ~0.240 GiB** | **1.35% summed instantaneous values** |

**Calculated:** 245.83 MiB / 7.656 GiB ≈ **3.14%** of Docker-assigned memory. This is **container memory only**, not Docker VM free capacity, and says nothing about a future six-node cluster's peak usage.

`docker system df` reported **16 images (5.979 GB, 3.082 GB reclaimable); 17 containers (3 active; 837.6 MB container footprint, 835.6 MB reclaimable); 2 volumes (114.2 MB, no reclaimable reported); 70 build-cache entries (1.071 GB, all reclaimable)**. These are shared with other projects; **do not prune or delete** containers/volumes belonging to Loyce Dairies or Floci. Stop unrelated services during formal tests **only with the student's approval** and restart them as needed, without deleting data.

`memory_pressure`: **system-wide memory free percentage 67%**, at that snapshot according to macOS. `Swapins=2469436`, `Swapouts=4086627` are **cumulative page counts**, not evidence of active swapping or a current out-of-memory condition; neither represents Docker guest free RAM. No abnormal CPU/RAM use was shown by these three currently running containers.

**Updated feasibility assessment:** Local Docker is a justified test plan, but the full replicated NIDH stack is **not yet proven to fit**; two physical cores and Docker's 7.66 GiB guest allocation remain constraints. No test result should be represented as a completed examination experiment.

### Root filesystem disk-space verification

Student-provided command:

```text
$ df -h /
Filesystem      Size  Used  Avail  Capacity  Mounted on
/dev/disk1s4s1  466Gi 8.7Gi 151Gi   6%       /
```

**Measured from provided terminal:** 151 GiB available (roughly 162 GB decimal) on `/`. This is the verified free-space figure for our planning. The root APFS volume may share storage with other volumes, so do not interpret 466Gi - 8.7Gi as unallocated space.

## Assessment against Annex A

Annex A standard host: >=4 CPU cores, 16 GB RAM, >=40 GB free disk. **The Mac has four logical CPU threads but only two physical cores**; label this deviation transparently and use the Annex A lighter-hardware provision as appropriate. Installed physical RAM matches 16 GB, while Docker currently has only 7.66 GiB. The student supplied `df -h /`: filesystem size **466 GiB**, used **8.7 GiB**, available **151 GiB**, capacity **6%** as reported. The **151 GiB available** clearly exceeds Annex A's **40 GB free** threshold. APFS/container accounting means size minus used need not equal available; use the tool-reported available figure.

`docker info` gives assigned resources, **not spare memory**, measured app throughput, or acceptance of the mandatory three-node database and replicated broker. Do not claim the stack is proven feasible.

## Measured / calculated / assumed labels

- **Measured (student-supplied):** physical cores 2, logical cores 4, Docker guest memory 8,221,085,696 bytes, Docker guest CPUs 4, CLI/Compose versions.
- **Calculated:** Docker guest memory ≈ 7.66 GiB; physical-to-logical core ratio 2:4.
- **Student-reported but not rechecked:** host RAM 16 GB; the prior ambiguous 163.48 GB storage estimate has been superseded by the `df -h /` measured figure.
- **Assumed/proposed:** starting workload scale `k=20`, broker/database technology, actual service RSS, safe CPU overhead, selected testable limits.

## Immediate feasibility gate

1. In Docker Desktop **Settings → Resources**, inspect assigned RAM/CPU, do not automatically assign all 16 GB to Docker. Keep adequate macOS headroom, observe memory pressure and swap. The existing allocation is ~7.66 GiB.
2. Run `docker ps`, `docker stats --no-stream`, `docker system df` and `memory_pressure` before running the cluster; record time, memory pressure and background services. Avoid exposing credentials/logging unrelated private containers in submitted evidence.
3. **M2 comparison:** prioritize broker candidates that satisfy **3 logical partitions and independently stoppable replicated nodes**, and DB candidates that satisfy **3 actually replicated distributed nodes**; verify licences and official docs. RabbitMQ *super streams* are a credible partitioned-stream candidate; distinguish them from ordinary quorum queues. Redpanda's production per-core memory recommendations make a three-broker local deployment a resource concern, though a development configuration can differ.
4. Test broker quorum and database replicas **separately**, then jointly; record container memory/CPU, health and recovery. Do not downgrade node counts because the laptop is limited.
5. If pressure/OOM or tests fail, use the Annex A approved lighter alternatives / academic lab, or revisit AWS through a NEW ADR. No infrastructure deployment has been authorized by these measurements.
6. Freeze actual k after proof: k is one of {20,10,5,2,1}. E3 still mandates 200 virtual users, Annex C twenty kill cycles, and E1 three ten-minute repeats.

## Sources / caveats

- Examination: UCU DSC3219 Advent 2026 examination paper Annex A.
- Docker Desktop resources: https://docs.docker.com/desktop/settings-and-maintenance/settings/
- RabbitMQ partitioned super streams, stream replication and confirms: https://www.rabbitmq.com/docs/streams
- Redpanda current self-managed broker memory sizing: https://docs.redpanda.com/streaming/current/deploy/redpanda/manual/production/requirements/

**AI assistance:** ChatGPT interpreted student terminal results and wrote this preliminary baseline; the student must validate and declare significant AI help in each relevant submission.
