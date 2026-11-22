# Milestone 3 — RabbitMQ OOM incident and quorum recovery

**Observation:** 2026-11-22 (UTC+3; incident timestamps are provided below in UTC).  
**Branch:** `milestone-3`.  
**Evidence provenance:** student-provided terminal outputs from Mac/Docker Desktop. These commands were not executed by ChatGPT on the student's computer.

## Failure observation

The initial monitoring snapshot at `2026-11-22T14:53:09.613272+00:00`, saved locally as `evidence/raw/m3-monitor-f0ed9fa293b1.json`, retrieved API and CockroachDB metrics but returned `rabbitmq_m3_queues: URLError`. A subsequent localhost request to RabbitMQ management `http://127.0.0.1:15682/api/overview` returned connection failure (`HTTP 000`).

`docker compose -f experiments/m2-rabbitmq/compose.yaml ps -a` showed `rmq1` and `rmq3` exited with code 137, while `rmq2` was up/healthy. `docker inspect` reported:

- `rmq1`: `ExitCode=137`, `OOMKilled=true`, `FinishedAt=2026-11-22T14:22:03.989959877Z`
- `rmq3`: `ExitCode=137`, `OOMKilled=true`, `FinishedAt=2026-11-22T14:22:03.435511665Z`

The one-point `docker stats --no-stream` captured **after** the two containers had stopped, and therefore does not establish their peak memory usage or whether individual 1-GiB caps versus global Docker pressure were responsible. Other project containers were also running; do not stop or modify unrelated projects.

## Non-destructive recovery

The student ran `docker compose -f experiments/m2-rabbitmq/compose.yaml start rmq1` and then verified `rmq1` was `running`, `healthy`, `OOMKilled=false`. The student started `rmq3` similarly and confirmed `running`, `healthy`, `OOMKilled=false`. `rmq2` remained healthy. Existing persistent volumes were retained; neither `down -v` nor queue purge was used.

## Post-recovery quorum status

The student executed `rabbitmq-queues quorum_status --vhost / <queue>` inside `rmq1` for each of the four M3 queues. All showed `rabbit@rmq2` as leader and `rabbit@rmq1` / `rabbit@rmq3` as followers, with all three entries `Membership=voter`. For each row, `Last Log Index`, `Last Written`, `Last Applied` and `Commit Index` matched as follows:

| M3 queue | Voting members | Leader | Matching written/applied/commit index |
|---|---:|---|---:|
| `nidh.m3.vaccination.p0` | 3/3 | `rabbit@rmq2` | 51 |
| `nidh.m3.vaccination.p1` | 3/3 | `rabbit@rmq2` | 32 |
| `nidh.m3.vaccination.p2` | 3/3 | `rabbit@rmq2` | 31 |
| `nidh.m3.sensor.readings` | 3/3 | `rabbit@rmq2` | 19 |

**Established:** the three RabbitMQ nodes recovered health, four M3 quorum queues have live 3/3 voting members and synchronized Raft positions as observed.

**Not yet established:** management API availability after recovery, point-in-time M3 queue depths after recovery, whether the OOM source was per-container or global memory pressure, complete global reconciliation after restart, zero loss under deliberate kill trials, RPO=0 or fault-tolerance across physical failure domains. This was an unplanned OOM incident, **not** a controlled or completed M4 E4/D1 test.

Next: rerun `PYTHONPATH=prototype python -m monitoring.snapshot` with the trusted local RabbitMQ .env loaded, inspect all components and errors, then consider a controlled synthetic health check; retain both failing and successful raw snapshot files. Significant AI assistance with documentation should be disclosed in the milestone submission.
