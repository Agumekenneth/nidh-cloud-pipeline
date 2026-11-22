# Milestone 3 — Five-Minute Demonstration Guide

**Status:** Script prepared; recording intentionally deferred.  
**Data:** Synthetic records only. Do not expose passwords, tokens or local .env files.

| Time | Show | Explain |
|---|---|---|
| 0:00–0:40 | Project heading / architecture overview | Purpose: synthetic vaccination and cold-chain pipeline; local single-host prototype |
| 0:40–1:30 | Previously recorded RabbitMQ and CockroachDB cluster evidence | Three logical broker nodes and three database nodes; physical-host limitation |
| 1:30–2:20 | API docs / queue membership output | Vaccination intake, three quorum partitions plus sensor queue, publisher confirms |
| 2:20–3:20 | Recorded successful integration smoke output | One canonical dose; two receipts; same UUID replay creates no extra receipt |
| 3:20–4:15 | Dashboard, monitoring evidence and prior reconciliation | Read restrictions; metrics; 10/10 ACKed UUIDs matched receipts in a previous controlled batch |
| 4:15–5:00 | Limitations and next milestone | All synthetic; no real SMS; single physical host; M4 performance/fault/reconciliation still pending |

## Suggested narration

**Introduction (0:00–0:40).** “This Milestone 3 prototype demonstrates a distributed pipeline for synthetic vaccination and cold-chain records. FastAPI receives events, RabbitMQ distributes them to workers, and CockroachDB stores processed results.”

**Architecture (0:40–1:30).** “The environment contains three RabbitMQ and three CockroachDB logical nodes in Docker. The current checks found all three broker nodes healthy and all three database nodes live. These are containers on one Mac, not independent physical failure domains.”

**Messaging (1:30–2:20).** “The vaccination stream is divided into three quorum queues, with a separate sensor queue. All four M3 queues showed three online voting members and one leader. Publisher confirmations acknowledge broker acceptance, not completed SQL processing.”

**Integrity (2:20–3:20).** “In the integration test, an original vaccination, a retry of the same UUID, and a different UUID for the same logical dose were submitted. The worker persisted one canonical vaccination and two submission receipts, demonstrating duplicate handling for the tested sequence.”

**Monitoring (3:20–4:15).** “The prototype includes monitored API endpoints, a dashboard, and role-restricted read access. A previous controlled run reconciled ten acknowledged UUIDs against database receipts.”

**Conclusion (4:15–5:00).** “Milestone 3 establishes working baseline functionality. It does not prove full production reliability. The prescribed scaled workload, controlled failure and durability experiments belong to Milestone 4.”

## Recording advice
Use existing saved terminal evidence rather than repeating expensive tests. If demonstrating the live dashboard, first ensure it is running without exposing secrets. Keep the final recording under the examination's five-minute maximum and confirm the examination's actual upload format and deadline.
