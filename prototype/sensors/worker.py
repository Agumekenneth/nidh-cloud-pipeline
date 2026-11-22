"""Single sensor consumer; separate queue isolates vaccination processing.

Atomic CockroachDB transaction inserts each unique sensor reading and,
for out-of-range temperatures, one MOCK SMS row. ACK follows commit only.
A transient DB error NACKs and exits; retry reuses same (sensor_id, ts).
"""
from __future__ import annotations

import json
import logging
import os
import signal
import time
import uuid
from typing import Any

import pika
import psycopg
from pydantic import ValidationError

from sensors.api import QUEUE, SensorReading

LOG = logging.getLogger("nidh.sensors")
DB_URL = "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable"


def assumed_range() -> tuple[float, float]:
    """2–8°C default is an explicit assumption, not an exam-given threshold."""
    lower = float(os.getenv("NIDH_SENSOR_MIN_C", "2.0"))
    upper = float(os.getenv("NIDH_SENSOR_MAX_C", "8.0"))
    if not (-40 <= lower < upper <= 60):
        raise ValueError("Invalid configured sensor safety range")
    return lower, upper


def process_reading(reading: SensorReading) -> str:
    lower, upper = assumed_range()
    alert = reading.temp_c < lower or reading.temp_c > upper
    # Stable natural key (sensor_id, ts) makes retries idempotent.
    # Two different values for the same key must not be silently overwritten.
    for attempt in range(6):
        try:
            with psycopg.connect(
                os.getenv("NIDH_DB_URL", DB_URL), connect_timeout=10
            ) as connection:
                with connection.transaction():
                    with connection.cursor() as cursor:
                        cursor.execute(
                            """INSERT INTO nidh_m3.public.sensor_readings
                               (sensor_id, facility_id, ts, temp_c, server_received_at)
                               VALUES (%s, %s, %s, %s, now())
                               ON CONFLICT (sensor_id, ts) DO NOTHING
                               RETURNING sensor_id""",
                            (reading.sensor_id, reading.facility_id, reading.ts, reading.temp_c),
                        )
                        inserted = cursor.fetchone()
                        if inserted is None:
                            cursor.execute(
                                """SELECT facility_id, temp_c
                                   FROM nidh_m3.public.sensor_readings
                                   WHERE sensor_id = %s AND ts = %s""",
                                (reading.sensor_id, reading.ts),
                            )
                            previous = cursor.fetchone()
                            if previous is None:
                                raise psycopg.errors.SerializationFailure(
                                    "concurrent sensor entry not yet visible"
                                )
                            if previous[0] != reading.facility_id or abs(float(previous[1]) - reading.temp_c) > 1e-9:
                                # Deterministic policy: keep initial reading,
                                # report conflicting measurement without overwrite.
                                return "conflict_existing_key"
                            return "duplicate"

                        if alert:
                            msg = (
                                "MOCK ONLY: Vaccine fridge sensor "
                                f"{reading.sensor_id} at {reading.facility_id} "
                                f"recorded {reading.temp_c:.2f} C outside "
                                f"ASSUMED safe range {lower:.1f}..{upper:.1f} C."
                            )
                            cursor.execute(
                                """INSERT INTO nidh_m3.public.mock_sms_alerts
                                   (alert_id, sensor_id, facility_id, reading_ts, temp_c, message)
                                   VALUES (%s, %s, %s, %s, %s, %s)
                                   ON CONFLICT (sensor_id, reading_ts) DO NOTHING""",
                                (
                                    uuid.uuid4(), reading.sensor_id, reading.facility_id,
                                    reading.ts, reading.temp_c, msg,
                                ),
                            )
                # SQL commit completed before returning.
            return "alert_mocked" if alert else "stored_normal"
        except (psycopg.errors.SerializationFailure, psycopg.errors.UniqueViolation):
            if attempt == 5:
                raise
            time.sleep(min(0.05 * (2 ** attempt), 0.8))
    raise RuntimeError("Sensor database transaction retry exhausted")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    user, password = os.getenv("NIDH_RMQ_USER"), os.getenv("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("Local RabbitMQ credentials are required")
    low, high = assumed_range()
    LOG.info("ASSUMED fridge safe range: %.1f to %.1f C", low, high)
    stopping = False

    def stop(_signum: int, _frame: Any) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.getenv("NIDH_RMQ_HOST", "127.0.0.1"),
            port=int(os.getenv("NIDH_RMQ_PORT", "5673")),
            credentials=pika.PlainCredentials(user, password),
            heartbeat=120, blocked_connection_timeout=30,
            connection_attempts=3, retry_delay=2,
        )
    )
    channel = connection.channel()
    channel.queue_declare(queue=QUEUE, passive=True)
    channel.basic_qos(prefetch_count=1)

    def handle(ch, method, properties, raw: bytes) -> None:
        nonlocal stopping
        try:
            data = json.loads(raw)
            reading = SensorReading.model_validate_json(json.dumps(data))
        except (ValueError, ValidationError, TypeError):
            # Poison message MUST NOT be silently lost: stop without ACK/NACK
            # so broker requeues it on channel close, pending reject-store support.
            LOG.exception("Invalid sensor message; stop pending durable reject handling")
            stopping = True
            return

        try:
            outcome = process_reading(reading)
        except Exception:
            LOG.exception("Sensor DB transaction failed; requeue and stop")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            stopping = True
            return
        ch.basic_ack(delivery_tag=method.delivery_tag)
        LOG.info("Sensor committed then ACKed: %s %s %s", reading.sensor_id, reading.ts, outcome)

    channel.basic_consume(queue=QUEUE, on_message_callback=handle, auto_ack=False)
    LOG.info("Listening on independent queue %s", QUEUE)
    try:
        while not stopping:
            connection.process_data_events(time_limit=1)
    finally:
        if channel.is_open:
            channel.close()
        if connection.is_open:
            connection.close()


if __name__ == "__main__":
    main()
