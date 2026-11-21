# ADR-001 — Examination prototype hosting

**Status:** **SUPERSEDED on 2026-11-20 by [ADR-003](ADR-003-local-examination-hosting.md).** This records an earlier hosting decision for auditability; AWS is no longer the primary examination execution plan. The remaining text is historical, not current instructions.  
**Branch:** `agume`  
**Decision subject:** Where to run the DSC3219 NIDH prototype.  
**Authority:** UCU DSC3219 exam paper, Part A, Part C §C3, Annex A §A1–A3.

## Context and exact examination requirement

Annex A's standard environment is **one physical or virtual machine** with at least **4 CPU cores, 16 GB RAM and 40 GB free disk**, running Docker (or equivalent) and Compose (or local Kubernetes). It expressly allows local and managed alternatives. No AWS-only requirement exists. The implementation must still show >=3 logical queue partitions and >=2 independently stoppable replicated broker/queue nodes (or managed multi-zone equivalent), plus a >=3-node replicated distributed database (or managed equivalent).

Student reports **2.5 GHz dual-core Intel Core i7, 16 GB LPDDR3, >200 GB free disk**, plus access to AWS credits (remaining balance/eligibility/expiry not yet checked). The laptop can support development and lighter testing, but a container cluster and load generator might contend for limited CPU. This is a *risk hypothesis*, not a benchmark.

## Alternatives compared

| Criteria | Local Mac with Docker | Single AWS EC2 VM with Docker Compose | 3+ AWS EC2 machines across AZs |
|---|---|---|---|
| Annex A compatible | Yes; smaller-hardware provisions may apply | Yes | Yes, with documented implementation |
| Scale resources | Limited by laptop | Configurable | Configurable across instances |
| Cluster member fault injection | Yes: independently stoppable containers | Yes: independently stoppable containers | Yes: physical hosts can fail separately |
| Actual host/AZ fault isolation | No | No | Possible when properly deployed across AZs |
| Supervised cold start dependence | Local OS/Docker | AWS and internet access | AWS/network and additional orchestration |
| Cost | No EC2 charges | EC2, EBS, network and optional IP charges; credits may offset eligible bills | Higher and more complex |
| Main failure risk | CPU/RAM contention | Remote connectivity and single EC2 host | Time/cost/networking complexity |

## Accepted approach

1. **Use one adequately sized AWS EC2 Linux VM running Docker Compose** as the primary target for the formal prototype and E1–E6 evidence, subject to credit/price/quota checks.
2. **Keep development on the MacBook and all code/configuration in GitHub branch `agume`**. The same Compose model should be portable; the local build is a fallback where feasible.
3. **Candidate size (Assumed, not committed):** `m6i.2xlarge` (8 vCPU, 32 GiB RAM) and 80 GiB of EBS. AWS lists its compute specification in SRC-07; 80 GiB is our sizing proposal, not the exam requirement. Smaller/larger instances may be selected after monitoring.
4. **Do not provision until** remaining AWS credits, expiry and relevant service eligibility, regional pricing, EC2 vCPU quota and connectivity are verified. Build monthly **gross recurring cost** independently of credits; the exam's ceiling is USD 8,000/month.
5. **Production design separately describes multi-AZ availability and regional DR**, including backups/replication and target RPO/RTO, while the one-VM examination prototype can only demonstrate logical node/container failures. Never claim actual AZ fault tolerance from one EC2 VM.

## Evidence and technical rationale

- **Exam-compliance:** Annex A §A1 permits a VM and Docker Compose. Local hardware is below the standard physical-core count, but Annex A allows lighter components or a larger permitted scale divisor, so local execution is *not forbidden*.
- **Sizing:** AWS's official EC2 general-purpose instance specifications list `m6i.2xlarge` with 8 vCPU and 32 GiB (SRC-07). More headroom is useful but has not been measured.
- **Failure-domain distinction:** AWS documents Availability Zones as separate deployment locations and recommends distributing EC2 across them for location-failure protection (SRC-08). A single EC2 host does not achieve that.
- **Cost controls:** AWS Budgets notifications can lag actual costs (SRC-09). EC2 stop does not eliminate EBS charges (SRC-10). Require manual stop and cost review, not reliance on budget alerts as hard limits.

## Mandatory verification / acceptance gates

- [ ] Confirm exact Moodle release date, deadline dates and supervisor's requirements for the supervised session.
- [ ] Confirm AWS credits remaining, expiry, eligibility, account budget, EC2 quotas and Region.
- [ ] Generate dated regional pricing estimate: instance-hours + EBS + public IPv4 + data transfer + backups/monitoring; note assumed hours/month.
- [ ] Test secure remote access, time sync, OS, container runtime, sufficient disk and measured CPU/RAM headroom.
- [ ] Confirm same Compose setup can be cold-started from documented command and rebuilt from clean source.
- [ ] Demonstrate **at least two replicated independently stoppable brokers and three logical partitions**; **at least three replicated DB nodes**.
- [ ] Run k=20 initial **test only** and revise k if justified; E3 still uses 200 concurrent virtual users. Freeze the official k before E1–E6.
- [ ] Rehearse representative node failures, queue draining, Annex C reconciliation and 20 D1 durability trials before formal examination.
- [ ] Record instance ID type (not public identity), region, vCPU, RAM, disk, instance uptime, software versions, timestamps, load and fault commands as evidence.
- [ ] Do not report short-term fault tests as proof of 99.95% annual ingestion uptime or live multi-AZ resilience.
- [ ] Maintain mock-only synthetic data, least-privilege IAM, restricted ingress, encrypted EBS and documented feasible TLS.
- [ ] Destroy generated data and cloud resources and submit the signed deletion declaration within seven days after panel.

## Main risks and mitigations

1. **AWS credits may not cover chosen instance:** check eligibility/balance/expiration and costs first; do not launch blindly.
2. **Network access fails in supervised session:** rehearse remote reconnect/SSH; keep local Docker fallback and examiner outage documentation.
3. **Single physical host failure:** limit prototype claims; production design uses independent AZs; do not use one-host results to claim zone RPO=0.
4. **Load testing suffers contention:** test CPU/memory/disk/queue limits and report actual measured thresholds.
5. **Database/broker technology may be too heavy or licensed:** defer final choices to M2 and provide real alternatives and licensing evidence.

## Decision ownership / AI use

The student agreed to the hosting direction, but must review every justification and modify it as appropriate. ChatGPT assisted with drafting this ADR; disclose this assistance in the relevant milestone AI-use declarations. Actual analysis, conclusions, measurements and recommendations in assessed work are the student's responsibility.

## Sources

- UCU DSC3219 Advent 2026 Examination Instructions and Annex A (course-provided primary document).
- [SRC-07] AWS EC2 instance types: https://docs.aws.amazon.com/ec2/latest/instancetypes/gp.html
- [SRC-08] AWS EC2 Regions and Zones: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-regions-availability-zones.html
- [SRC-09] AWS Budgets: https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html
- [SRC-10] AWS EC2 instance lifecycle: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html
