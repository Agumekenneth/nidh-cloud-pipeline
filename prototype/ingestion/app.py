"""Synthetic-only NIDH vaccination batch ingestion.

ACK boundary: HTTP 200 only after synchronous positive RabbitMQ publisher
confirm for every record. Partial batch failures return HTTP 503 with no
success acknowledgement; client must retry the SAME UUIDs. Broker messages
may already have been confirmed, requiring downstream UUID idempotency.

M3 first implementation slice. Processing, durable DB receipts and sensor
isolation still require implementation.
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from threading import Lock
from typing import Annotated, Literal

import pika
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from monitoring.stats import RECORDER

APP_NAME = "NIDH Synthetic Vaccination Ingestion"
EXCHANGE = "nidh.m3.vaccination.partitions"
CHILD_RE = re.compile(r"^SYN-\d{10}$")
FACILITY_RE = re.compile(r"^F\d{4}$")
DISTRICT_RE = re.compile(r"^D\d{3}$")
VACCINES = {"BCG", "OPV", "PENTA", "PCV", "ROTA", "IPV", "MCV"}
LOCK = Lock()
METRICS = {"requests": 0, "confirmed_records": 0, "failed_batches": 0}

app = FastAPI(title=APP_NAME, version="0.1.0", docs_url="/docs")

# Separate synthetic sensor API; never publishes to vaccination partitions.
from sensors.api import router as sensor_router
app.include_router(sensor_router)

# Read-only, role-scoped dashboard and audited aggregate API.
from read.api import router as read_router
app.include_router(read_router)


class VaccinationRecord(BaseModel):
    # FastAPI deserializes HTTP JSON into Python strings for UUID/datetime.
    # Model-wide strict=True rejects those legitimate wire representations.
    # Keep extra fields forbidden and dose_no as a strict integer instead.
    model_config = ConfigDict(extra="forbid")

    record_id: uuid.UUID
    child_id: str
    facility_id: str
    district_id: str
    vaccine_code: Literal["BCG", "OPV", "PENTA", "PCV", "ROTA", "IPV", "MCV"]
    dose_no: Annotated[int, Field(strict=True, ge=1, le=3)]
    batch_no: str = Field(min_length=1, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    administered_at: datetime
    device_ts: datetime
    synthetic: Literal[True] = True
    # Annex B synthetic payload sizing. None preserves older client wire format.
    payload_padding: str | None = Field(default=None, max_length=1024)

    @field_validator("payload_padding")
    @classmethod
    def synthetic_padding_only(cls, value: str | None) -> str | None:
        if value is not None and any(char != "X" for char in value):
            raise ValueError("payload_padding must contain only synthetic X characters")
        return value

    @field_validator("record_id")
    @classmethod
    def check_uuid_version(cls, value: uuid.UUID) -> uuid.UUID:
        if value.version != 4:
            raise ValueError("record_id must be UUIDv4")
        return value

    @field_validator("child_id")
    @classmethod
    def check_child(cls, value: str) -> str:
        if not CHILD_RE.fullmatch(value):
            raise ValueError("child_id must be SYN- followed by ten digits")
        return value

    @field_validator("facility_id")
    @classmethod
    def check_facility(cls, value: str) -> str:
        if not FACILITY_RE.fullmatch(value) or not (1 <= int(value[1:]) <= 3200):
            raise ValueError("facility_id must be F0001..F3200")
        return value

    @field_validator("district_id")
    @classmethod
    def check_district(cls, value: str) -> str:
        if not DISTRICT_RE.fullmatch(value) or not (1 <= int(value[1:]) <= 150):
            raise ValueError("district_id must be D001..D150")
        return value

    @field_validator("batch_no", "device_id")
    @classmethod
    def check_synthetic_prefix(cls, value: str) -> str:
        if not value.startswith("SYN-"):
            raise ValueError("field must be synthetic and start with SYN-")
        return value

    @field_validator("administered_at", "device_ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        return value


class VaccinationBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    records: list[VaccinationRecord] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def reject_duplicate_record_ids(self):
        ids = [record.record_id for record in self.records]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate record_id within the same batch")
        return self


def publish_records(batch: VaccinationBatch) -> tuple[int, float]:
    """Return confirmed count and elapsed milliseconds; raise on uncertainty.

    A RabbitMQ publisher-confirm waits for quorum handling of every persistent
    message. This does NOT mean the CockroachDB worker has committed it yet.
    """
    user = os.getenv("NIDH_RMQ_USER")
    password = os.getenv("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("broker credentials missing; set NIDH_RMQ_USER/PASSWORD")
    params = pika.ConnectionParameters(
        host=os.getenv("NIDH_RMQ_HOST", "127.0.0.1"),
        port=int(os.getenv("NIDH_RMQ_PORT", "5673")),
        virtual_host="/",
        credentials=pika.PlainCredentials(user, password),
        heartbeat=60,
        blocked_connection_timeout=20,
        connection_attempts=2,
        retry_delay=1,
        socket_timeout=10,
    )
    start = time.monotonic()
    confirmed = 0
    connection = pika.BlockingConnection(params)
    try:
        channel = connection.channel()
        # Fail closed if the expected replicated exchange is not provisioned.
        channel.exchange_declare(exchange=EXCHANGE, passive=True)
        channel.confirm_delivery()
        for record in batch.records:
            data = record.model_dump(mode="json", exclude_none=True)
            data["server_received_at"] = datetime.now(timezone.utc).isoformat()
            result = channel.basic_publish(
                exchange=EXCHANGE,
                routing_key=record.child_id,
                body=json.dumps(data, separators=(",", ":")).encode("utf-8"),
                mandatory=True,
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=2,
                    message_id=str(record.record_id),
                    timestamp=int(time.time()),
                ),
            )
            # Pika 1.5 blocking channel returns None after synchronous ACK.
            # NackError / UnroutableError is raised for negative outcomes.
            if result is False:
                raise RuntimeError("negative broker publishing result")
            confirmed += 1
    finally:
        if connection.is_open:
            connection.close()
    return confirmed, (time.monotonic() - start) * 1000


@app.get("/health")
def health() -> dict[str, str]:
    # Liveness only, not a broker quorum readiness claim.
    return {"status": "alive", "component": "ingestion", "mode": "synthetic-only"}


@app.get("/metrics")
def metrics() -> dict[str, int]:
    with LOCK:
        return dict(METRICS)


@app.get("/metrics/detailed")
def detailed_metrics() -> dict:
    """In-process counters, 60-second rates and observed producer ACK percentiles."""
    return RECORDER.snapshot()


@app.post("/v1/vaccinations/batch")
def ingest_vaccinations(batch: VaccinationBatch):
    with LOCK:
        METRICS["requests"] += 1
    RECORDER.request("vaccination")
    try:
        count, duration_ms = publish_records(batch)
    except Exception as exc:
        # Never return HTTP success for a batch with uncertain broker confirms.
        # Deliberately do not echo secrets or full exception text.
        with LOCK:
            METRICS["failed_batches"] += 1
        RECORDER.failure("vaccination")
        raise HTTPException(
            status_code=503,
            detail={
                "error": "broker_confirmation_not_complete",
                "retry": "Retry the exact same record_id values after connectivity recovers",
                "warning": "Some records might already be confirmed; downstream idempotency is required",
            },
        ) from exc

    with LOCK:
        METRICS["confirmed_records"] += count
    RECORDER.success("vaccination", count, duration_ms)
    return {
        "status": "acknowledged",
        "ack_stage": "rabbitmq_quorum_publisher_confirm",
        "confirmed_records": count,
        "record_ids": [str(record.record_id) for record in batch.records],
        "elapsed_ms": round(duration_ms, 3),
        "database_persisted": False,
    }
