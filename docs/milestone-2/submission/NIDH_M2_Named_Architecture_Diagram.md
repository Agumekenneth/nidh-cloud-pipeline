# NIDH — Milestone 2 Named Architecture

**Companion editable diagram to the Milestone 2 six-page technology selection report.** The report's separately provided PDF contains the printable architecture figure; this file provides a version-controlled, editable Mermaid representation of the selected technology layers.

```mermaid
flowchart TB
    subgraph Sources["Wholly synthetic input channels"]
      Tablets["Offline mobile tablets / HTTPS batch synchronization"]
      Sms["Mock SMS / USSD clinic adapter"]
      Sensors["Vaccine-fridge temperature sensors"]
    end

    API["Python FastAPI ingestion gateway<br/>Validate IDs and batches; ACK only after quorum publisher confirmations"]

    subgraph Brokers["RabbitMQ 4.3.8: three independently stoppable brokers"]
      Exchange["x-modulus-hash vaccination exchange<br/>stable child-key routing"]
      Q0["Vaccination partition p0<br/>3-voter quorum queue"]
      Q1["Vaccination partition p1<br/>3-voter quorum queue"]
      Q2["Vaccination partition p2<br/>3-voter quorum queue"]
      SQ["Separate sensor queue / back-pressure"]
    end

    Worker["Python validation / deduplication processor<br/>manual consume ACK + bounded retry"]
    Reject["SQL reject / audit table"]
    MockAlerts["Mock SMS reminders and fridge alerts"]

    subgraph DB["CockroachDB v26.2.12: 3-node distributed SQL (Raft-replicated ranges)"]
      Receipt["UUID submission receipts<br/>atomic transaction with canonical dose"]
      Dose["Canonical vaccinations<br/>UNIQUE(child_id, vaccine_code, dose_no)"]
      ReadModel["District aggregates / versioned updates"]
    end

    ReadAPI["FastAPI read layer<br/>role/district checks + audit + TTL cache"]
    Viewers["District officer / national analyst / public summary dashboard"]
    Metrics["Structured throughput / ACK latency / error / lag metrics"]
    Backup["Encrypted backup and regional DR plan<br/>Production design only"]

    Tablets --> API
    Sms --> API
    API --> Exchange
    Exchange --> Q0 & Q1 & Q2
    Sensors --> SQ
    Q0 & Q1 & Q2 --> Worker
    SQ --> Worker
    Worker --> Receipt
    Worker --> Dose
    Worker --> Reject
    Worker --> MockAlerts
    Receipt --> ReadModel
    Dose --> ReadModel
    ReadModel --> ReadAPI
    ReadAPI --> Viewers
    API -.-> Metrics
    Brokers -.-> Metrics
    Worker -.-> Metrics
    DB -.-> Metrics
    DB -.-> Backup
```

## Architecture and evidence limits

- **Measured:** three RabbitMQ brokers, three quorum-queue logical partitions with 3 voting replicas per queue, 60/60 positive publisher-confirm calls, graceful/SIGKILL broker failover with UUID retention and recovery; three live CockroachDB nodes with observed 3-voter range replication; SQL uniqueness/receipt transaction and graceful database-node failover with record retention.
- **Proposed, not implemented:** ingestion API, consumer/validation, sensor isolation, role-enforced read API, cache, mock notifications, monitoring integration, production TLS/security and independently hosted three-AZ deployment.
- **ACK boundary:** success response to the client only once each record being acknowledged has been confirmed by a replicated RabbitMQ quorum queue. Broker acceptance is separate from later SQL persistence; Annex C logs must reconcile all ACKed UUIDs against database receipts after drain.
- **Fault-domain caveat:** all three DB and broker replicas run on the student's one MacBook in the prototype; this is not multi-AZ physical redundancy.
- **Sensitive information:** use wholly synthetic records and mock SMS only. The current CockroachDB test uses `--insecure` and is not a deployable production security configuration.

**Exam note:** The named production multi-zone diagram in Milestone 1 is the model for separate physical failure zones; this diagram focuses on technology components and logical data flows and should not be misread as an evidence-backed physical multi-zone deployment.
