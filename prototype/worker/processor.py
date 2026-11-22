"""Milestone 3 synthetic-only RabbitMQ-to-CockroachDB vaccination processor.

Consumes all three dedicated M3 quorum queues, validates each message and
persists one canonical dose plus one per-record UUID receipt transactionally.
RabbitMQ basic_ack is sent ONLY after committed SQL outcome.

Run from repository root:
  PYTHONPATH=prototype python -m worker.processor

This is an initial, single-worker integration component, not a production
high-availability implementation or a completed Annex C reconciliation.
"""
from __future__ import annotations

import base64
import hashlib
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

from ingestion.app import VaccinationRecord

LOG = logging.getLogger("nidh.worker")
QUEUES = tuple(f"nidh.m3.vaccination.p{i}" for i in range(3))
ALLOWED_ATTEMPTS = 6


class PermanentProcessingError(Exception):
    """Invalid/malformed message, safely quarantined in SQL."""


def fingerprint(data: dict[str, Any]) -> str:
    """Hash immutable submitted fields, not delivery/receipt metadata.

    The producer writes server_received_at separately on each retry. Thus it
    must not affect UUID replay identity. The canonical JSON hash also excludes
    other broker-derived values (message properties).
    """
    payload = dict(data)
    payload.pop("server_received_at", None)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_record(raw: bytes) -> tuple[VaccinationRecord, dict[str, Any]]:
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise PermanentProcessingError("message body is not a JSON object")
        # The ingestion API adds a transport timestamp after validating the
        # client record. Keep it for SQL, but exclude it from the strict
        # VaccinationRecord schema; do NOT permit other extra client fields.
        client_fields = dict(payload)
        client_fields.pop("server_received_at", None)
        record = VaccinationRecord.model_validate_json(json.dumps(client_fields))
    except (UnicodeDecodeError, json.JSONDecodeError, ValidationError, ValueError, TypeError) as exc:
        raise PermanentProcessingError("invalid synthetic vaccination payload") from exc
    return record, payload


def connect_db() -> psycopg.Connection:
    return psycopg.connect(
        os.getenv(
            "NIDH_DB_URL",
            "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable",
        ),
        connect_timeout=10,
        autocommit=False,
    )


def process_valid(record: VaccinationRecord, data: dict[str, Any]) -> str:
    """Atomically record UUID outcome and canonical vaccination; retry 40001.

    Same UUID and same immutable payload => idempotent replay.
    Same UUID with different payload => append-only misuse audit, not overwrite.
    Different UUID for existing logical dose => duplicate receipt referencing
    the existing canonical dose, not a second vaccination.
    """
    record_id = record.record_id
    digest = fingerprint(data)
    for attempt in range(ALLOWED_ATTEMPTS):
        try:
            with connect_db() as connection:
                with connection.transaction():
                    with connection.cursor() as cursor:
                        # NOTE: a concurrent identical UUID transaction may
                        # race on its primary key. Retry handles 40001 and
                        # uniqueness constraint races after inspecting outcome.
                        cursor.execute(
                            "SELECT payload_sha256, outcome "
                            "FROM nidh_m3.public.submission_receipts "
                            "WHERE record_id = %s",
                            (record_id,),
                        )
                        receipt = cursor.fetchone()
                        if receipt:
                            existing_hash, existing_outcome = receipt
                            if existing_hash == digest:
                                return "replay_" + existing_outcome
                            cursor.execute(
                                "INSERT INTO nidh_m3.public.record_id_conflicts "
                                "(conflict_id, record_id, original_payload_sha256, "
                                "conflicting_payload_sha256, reason) "
                                "VALUES (%s, %s, %s, %s, %s)",
                                (
                                    uuid.uuid4(), record_id, existing_hash, digest,
                                    "record_id reused with different immutable payload",
                                ),
                            )
                            return "uuid_payload_conflict"

                        dose_id = uuid.uuid4()
                        cursor.execute(
                            """INSERT INTO nidh_m3.public.vaccinations (
                                dose_id, first_record_id, child_id, facility_id,
                                district_id, vaccine_code, dose_no, batch_no,
                                device_id, administered_at, device_ts,
                                server_received_at
                            ) VALUES (
                                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                            )
                            ON CONFLICT (child_id, vaccine_code, dose_no) DO NOTHING
                            RETURNING dose_id""",
                            (
                                dose_id, record_id, record.child_id,
                                record.facility_id, record.district_id,
                                record.vaccine_code, record.dose_no,
                                record.batch_no, record.device_id,
                                record.administered_at, record.device_ts,
                                data["server_received_at"],
                            ),
                        )
                        inserted = cursor.fetchone()
                        if inserted:
                            canonical_id = inserted[0]
                            outcome = "accepted"
                        else:
                            cursor.execute(
                                "SELECT dose_id FROM nidh_m3.public.vaccinations "
                                "WHERE child_id = %s AND vaccine_code = %s AND dose_no = %s",
                                (record.child_id, record.vaccine_code, record.dose_no),
                            )
                            existing = cursor.fetchone()
                            if existing is None:
                                raise psycopg.errors.SerializationFailure(
                                    "conflicting canonical row not yet visible"
                                )
                            canonical_id = existing[0]
                            outcome = "duplicate"

                        cursor.execute(
                            "INSERT INTO nidh_m3.public.submission_receipts "
                            "(record_id, payload_sha256, dose_id, outcome) "
                            "VALUES (%s, %s, %s, %s)",
                            (record_id, digest, canonical_id, outcome),
                        )
                # IMPORTANT: the inner transaction context has committed here.
            return outcome
        except psycopg.errors.SerializationFailure:
            if attempt + 1 == ALLOWED_ATTEMPTS:
                raise
            time.sleep(min(0.04 * (2 ** attempt), 0.7))
        except psycopg.errors.UniqueViolation:
            # Concurrent identical UUID: transaction rolls back, then query
            # receipt on a fresh serializable transaction. No message ack yet.
            if attempt + 1 == ALLOWED_ATTEMPTS:
                raise
            time.sleep(min(0.04 * (2 ** attempt), 0.7))
    raise RuntimeError("SQL retry loop exceeded")


def quarantine(raw: bytes, reason: str) -> None:
    """Persist an invalid payload before acknowledging it.

    The raw body is encoded as base64, stored only on synthetic local DB.
    The table is deliberately separate from accepted UUID receipts because
    malformed data may have no valid UUID at all.
    """
    digest = hashlib.sha256(raw).hexdigest()
    with connect_db() as connection:
        with connection.transaction():
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO nidh_m3.public.rejected_messages "
                    "(rejection_id, payload_sha256, raw_message_base64, reason) "
                    "VALUES (%s, %s, %s, %s)",
                    (
                        uuid.uuid4(), digest, base64.b64encode(raw).decode(),
                        reason[:160],
                    ),
                )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    user = os.getenv("NIDH_RMQ_USER")
    password = os.getenv("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("Set NIDH_RMQ_USER and NIDH_RMQ_PASSWORD locally")
    stopping = False

    def request_stop(_signum: int, _frame: Any) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    params = pika.ConnectionParameters(
        host=os.getenv("NIDH_RMQ_HOST", "127.0.0.1"),
        port=int(os.getenv("NIDH_RMQ_PORT", "5673")),
        credentials=pika.PlainCredentials(user, password),
        heartbeat=120,
        blocked_connection_timeout=30,
        socket_timeout=15,
        connection_attempts=3,
        retry_delay=2,
    )
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    channel.basic_qos(prefetch_count=1)
    for queue in QUEUES:
        channel.queue_declare(queue=queue, passive=True)

    def on_message(ch, method, properties, body):
        nonlocal stopping
        try:
            record, data = parse_record(body)
        except PermanentProcessingError:
            try:
                quarantine(body, "invalid_synthetic_vaccination_payload")
            except Exception:
                LOG.exception("Database quarantine failed; leaving message unacked")
                ch.basic_nack(method.delivery_tag, requeue=True)
                stopping = True
                return
            ch.basic_ack(method.delivery_tag)
            LOG.warning("Rejected malformed message (durably quarantined)")
            return

        try:
            if not isinstance(data.get("server_received_at"), str):
                raise PermanentProcessingError("missing server_received_at")
            outcome = process_valid(record, data)
        except PermanentProcessingError:
            try:
                quarantine(body, "missing_server_received_at")
            except Exception:
                LOG.exception("Quarantine failed; leaving message for retry")
                ch.basic_nack(method.delivery_tag, requeue=True)
                stopping = True
                return
            ch.basic_ack(method.delivery_tag)
            LOG.warning("Rejected invalid message metadata (durably quarantined)")
            return
        except Exception:
            LOG.exception(
                "Database processing failed for record %s; requeue and stop",
                record.record_id,
            )
            ch.basic_nack(method.delivery_tag, requeue=True)
            stopping = True
            return

        ch.basic_ack(method.delivery_tag)
        LOG.info("SQL committed; ACK record_id=%s outcome=%s", record.record_id, outcome)

    for queue in QUEUES:
        channel.basic_consume(queue=queue, on_message_callback=on_message, auto_ack=False)
    LOG.info("Listening on %s; Ctrl+C stops after current callback", ", ".join(QUEUES))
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
