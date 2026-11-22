"""Sensor ingestion endpoint: dedicated durable RabbitMQ quorum queue.

Synthetic only; timestamp and range are validated before producer confirmation.
No real SMS communication exists. The configurable safe range is an ASSUMPTION.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
from datetime import datetime
from typing import Annotated

import pika
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from monitoring.stats import RECORDER

QUEUE = "nidh.m3.sensor.readings"
router = APIRouter()
SENSOR_ID = re.compile(r"^SYN-SENSOR-\d{4}$")
FACILITY = re.compile(r"^F\d{4}$")


class SensorReading(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sensor_id: str
    facility_id: str
    ts: datetime
    temp_c: Annotated[float, Field(ge=-40, le=60)]

    @field_validator("sensor_id")
    @classmethod
    def valid_sensor(cls, value: str) -> str:
        if not SENSOR_ID.fullmatch(value):
            raise ValueError("sensor_id must be SYN-SENSOR- followed by 4 digits")
        n = int(value[-4:])
        if not 1 <= n <= 3200:
            raise ValueError("sensor_id must be in 0001..3200")
        return value

    @field_validator("facility_id")
    @classmethod
    def valid_facility(cls, value: str) -> str:
        if not FACILITY.fullmatch(value) or not 1 <= int(value[1:]) <= 3200:
            raise ValueError("facility_id must be F0001..F3200")
        return value

    @field_validator("ts")
    @classmethod
    def timezone_required(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("sensor timestamp must have a timezone")
        return value

    @field_validator("temp_c")
    @classmethod
    def finite_temperature(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("temperature must be finite")
        return value


def publish_sensor(reading: SensorReading) -> float:
    """Synchronous publisher confirm; HTTP ACK is not a DB commit."""
    user = os.getenv("NIDH_RMQ_USER")
    password = os.getenv("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("Missing local RabbitMQ credentials")
    params = pika.ConnectionParameters(
        host=os.getenv("NIDH_RMQ_HOST", "127.0.0.1"),
        port=int(os.getenv("NIDH_RMQ_PORT", "5673")),
        credentials=pika.PlainCredentials(user, password),
        heartbeat=60,
        blocked_connection_timeout=20,
        socket_timeout=10,
        connection_attempts=2,
        retry_delay=1,
    )
    started = time.monotonic()
    connection = pika.BlockingConnection(params)
    try:
        channel = connection.channel()
        channel.queue_declare(queue=QUEUE, passive=True)
        channel.confirm_delivery()
        result = channel.basic_publish(
            exchange="", routing_key=QUEUE,
            body=json.dumps(reading.model_dump(mode="json"), separators=(",", ":")).encode(),
            mandatory=True,
            properties=pika.BasicProperties(
                content_type="application/json", delivery_mode=2,
            ),
        )
        if result is False:
            raise RuntimeError("RabbitMQ publisher confirmation negative")
    finally:
        if connection.is_open:
            connection.close()
    return (time.monotonic() - started) * 1000


@router.post("/v1/sensors/readings")
def ingest_sensor(reading: SensorReading):
    RECORDER.request("sensor")
    try:
        duration_ms = publish_sensor(reading)
    except Exception as exc:
        RECORDER.failure("sensor")
        raise HTTPException(status_code=503, detail={
            "error": "sensor_broker_confirmation_not_complete",
            "retry": "Retry with identical sensor_id and ts; outcome is uncertain",
        }) from exc
    RECORDER.success("sensor", 1, duration_ms)
    return {
        "status": "acknowledged",
        "ack_stage": "rabbitmq_sensor_quorum_publisher_confirm",
        "sensor_id": reading.sensor_id,
        "ts": reading.ts.isoformat(),
        "elapsed_ms": round(duration_ms, 3),
        "database_persisted": False,
    }
