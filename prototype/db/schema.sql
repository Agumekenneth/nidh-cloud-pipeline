-- NIDH Milestone 3: operational SQL schema.
-- Entirely synthetic records. Local CockroachDB v26.2.12 only.
-- This creates a NEW database and does not change the M2 pilot database.
-- Safe to apply repeatedly (IF NOT EXISTS).
--
-- Integrity invariants:
--  1. One canonical row for a (child_id, vaccine_code, dose_no).
--  2. Each submission UUID has at most one durable outcome.
--  3. Accepted/duplicate receipts point to canonical doses.
--  4. Malformed/rejected messages may have a NULL canonical dose.
--  5. A reused record UUID with a different payload hash is a conflict,
--     NOT permission to overwrite the first receipt.

CREATE DATABASE IF NOT EXISTS nidh_m3;

CREATE TABLE IF NOT EXISTS nidh_m3.public.vaccinations (
    dose_id UUID PRIMARY KEY,
    first_record_id UUID NOT NULL UNIQUE,
    child_id STRING NOT NULL CHECK (child_id LIKE 'SYN-%'),
    facility_id STRING NOT NULL CHECK (facility_id LIKE 'F%'),
    district_id STRING NOT NULL CHECK (district_id LIKE 'D%'),
    vaccine_code STRING NOT NULL,
    dose_no INT NOT NULL CHECK (dose_no BETWEEN 1 AND 3),
    batch_no STRING NOT NULL CHECK (batch_no LIKE 'SYN-%'),
    device_id STRING NOT NULL CHECK (device_id LIKE 'SYN-%'),
    administered_at TIMESTAMPTZ NOT NULL,
    device_ts TIMESTAMPTZ NOT NULL,
    server_received_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT vaccination_logical_dose_unique
       UNIQUE (child_id, vaccine_code, dose_no)
);

CREATE INDEX IF NOT EXISTS vaccinations_district_administered_idx
ON nidh_m3.public.vaccinations (district_id, administered_at);

CREATE TABLE IF NOT EXISTS nidh_m3.public.submission_receipts (
    record_id UUID PRIMARY KEY,
    payload_sha256 STRING NOT NULL,
    dose_id UUID NULL REFERENCES nidh_m3.public.vaccinations(dose_id),
    outcome STRING NOT NULL CHECK (outcome IN ('accepted', 'duplicate', 'rejected')),
    reason STRING NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT valid_receipt_outcome CHECK (
        (outcome IN ('accepted', 'duplicate') AND dose_id IS NOT NULL)
        OR
        (outcome = 'rejected' AND dose_id IS NULL AND reason IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS receipts_outcome_processed_idx
ON nidh_m3.public.submission_receipts (outcome, processed_at);

-- Append-only record UUID misuse / conflicting payload audit.
-- Never replace an existing receipt on UUID collision.
CREATE TABLE IF NOT EXISTS nidh_m3.public.record_id_conflicts (
    conflict_id UUID PRIMARY KEY,
    record_id UUID NOT NULL,
    original_payload_sha256 STRING NOT NULL,
    conflicting_payload_sha256 STRING NOT NULL,
    reason STRING NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT conflict_hashes_different
        CHECK (original_payload_sha256 != conflicting_payload_sha256)
);

-- Durable quarantine for malformed messages (including invalid UUIDs).
-- Ingestion normally rejects these; the worker must not endlessly requeue
-- hostile/corrupt messages or acknowledge them before durable persistence.
CREATE TABLE IF NOT EXISTS nidh_m3.public.rejected_messages (
    rejection_id UUID PRIMARY KEY,
    payload_sha256 STRING NOT NULL,
    raw_message_base64 STRING NOT NULL,
    reason STRING NOT NULL,
    rejected_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- The following queries verify that schemas exist after applying.
SHOW TABLES FROM nidh_m3.public;

-- No schema creation step proves worker transaction/replay correctness.
-- The later worker must use serializable transactions with retry on SQLSTATE 40001,
-- confirm UUID/payload matching, and ACK RabbitMQ only after DB commit.
