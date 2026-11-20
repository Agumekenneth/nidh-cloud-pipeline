# M1 architecture sketches — hypotheses to review

> **NOT A FINAL DESIGN OR SUBMISSION.** These diagrams explain the system concept. Student must verify technologies, safety, failure domains, partitioning, ACK semantics, availability and privacy before using them academically. Technical references and candidate comparisons live in `../references/REFERENCE_REGISTER.md`.

## 1. Logical pipeline

```mermaid
flowchart TD
  TAB["Offline tablet / clinic batch sync"] --> API["TLS ingestion gateway / API"]
  SMSIN["Synthetic SMS-USSD simulator"] --> API
  SENSOR["Synthetic fridge sensors"] --> API
  API --> VQ["Vaccination durable replicated stream"]
  API --> SQ["Independent sensor durable stream"]
  VQ --> VP["Vaccination consumer: validate/dedupe/version check"]
  SQ --> SP["Sensor consumer: validate/range check"]
  VP --> DB[("Replicated distributed operational database")]
  SP --> DB
  VP --> REJ["Reject/dead-letter records"]
  SP --> REJ
  VP --> MOCK["Mock caregiver SMS log"]
  SP --> ALERT["Mock fridge alert log"]
  DB --> AGG["Incremental district aggregates / cache"]
  DB --> ANALYTICS["Separate analytical store/path"]
  AGG --> READ["Role-enforcing audited read API"]
  ANALYTICS --> READ
  READ --> DASH["District/national/public dashboard"]
  API -. "ACK only once every record in batch passes durability gate" .-> TAB
```

**Unresolved design gates:** Why a chosen broker or queue is safe under one-node failure; how a batch's messages are atomically or unambiguously acknowledged; separate sensor capacity; consumer recovery; DB transaction/shard semantics; cache freshness; how public data is aggregated without exposing child records.

## 2. Production fault-domain concept (not the Docker test environment)

```mermaid
flowchart TD
  LB["Health-checked load balancer"]
  subgraph AZ1["Zone 1"]
    A1["API replica"] --> M1["Broker replica 1"]
    D1[("DB node 1")]
  end
  subgraph AZ2["Zone 2"]
    A2["API replica"] --> M2["Broker replica 2"]
    D2[("DB node 2")]
  end
  subgraph AZ3["Zone 3"]
    A3["API replica"] --> M3["Broker replica 3"]
    D3[("DB node 3")]
  end
  LB --> A1 & A2 & A3
  M1 <-->|"replication / leader election"| M2
  M2 <-->|"replication / leader election"| M3
  M1 <-->|"replication / leader election"| M3
  D1 <-->|"replication / consensus"| D2
  D2 <-->|"replication / consensus"| D3
  D1 <-->|"replication / consensus"| D3
```

**Warning:** Separate Docker containers on one laptop are not separate physical fault domains. Production availability-zone claims must be supported by an actual deployment model and availability calculations, not extrapolated from container tests.

## 3. Provisional ACK sequence

```mermaid
sequenceDiagram
  participant C as Offline tablet
  participant A as Ingestion API
  participant B as Replicated broker
  participant P as Processor
  participant D as Distributed DB
  C->>A: Batch of stable record UUIDs
  A->>A: Validate request / verify ownership
  A->>B: Publish durable batch or messages with batch tracking
  B-->>A: Positive replication/persistence confirmations
  alt Entire accepted batch confirmed
    A-->>C: Success; record IDs durably acknowledged
  else Any uncertain or failed confirmation
    A-->>C: Explicit retryable response, no success ACK
  end
  B->>P: At-least-once delivery
  P->>D: Idempotent transaction/conditional write
  D-->>P: Committed / conflict / reject
  P-->>B: Consumer ACK after safe handling
```

A broker publisher confirmation is **not** a database commit. Annex C expects accepted records to be present in the database *after queues drain*; the ingestion ACK may predate DB materialisation only if the acknowledged records remain durably recoverable. Batch partial-commit behavior is an open engineering decision.

## 4. Split-brain illustration

```mermaid
flowchart LR
  A["Broker/database member A"] --- P{"Network partition"}
  P --- B["Members B and C — majority"]
  A -. "no safe minority commits" .-> STOP["Reject/hold unsafe writes"]
  B --> LIVE["Majority elects/retains leader"]
  LIVE --> REC["Restore link, reconcile and catch up"]
```

## 5. Overload illustration

```mermaid
flowchart LR
  MANY["Burst: tablets reconnect"] --> G["Gateway rate limits"]
  G --> BUF["Replicated vaccination buffer"]
  BUF --> WR["Bounded worker concurrency"]
  WR --> DB[("DB writes")]
  BUF -. "High lag / watermarks" .-> BACK["Back-pressure + retry-after + exponential backoff/jitter"]
  BACK -. "Slow client retry" .-> MANY
  SENSOR["Sensors"] --> ISOLATED["Separate queue/workers"]
```

## Student design decisions still to make
- Operational database: evaluate at least two credible candidates, cluster resource footprint, transaction semantics and hot-key mitigation.
- Broker: three logical partitions **plus** >=2 replicated independently stoppable nodes; a three-member quorum design may be preferable but is not yet selected.
- Conflict policy: preserve evidence for concurrent changes rather than silently overwriting.
- RPO/RTO/availability: design and calculate; the short-term single-machine prototype cannot prove annual target uptime or real multi-zone resilience.
- Privacy: TLS coverage, at-rest encryption, two enforced read roles, audit log, host location; only generated data and mock SMS.
