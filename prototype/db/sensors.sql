-- M3 synthetic fridge sensor path, separate from vaccination dose/receipt tables.
-- Safe to re-run: CREATE IF NOT EXISTS. No real SMS gateway exists.
-- ASSUMED policy: safe storage temperature range 2.0..8.0 Celsius.
-- The sensor worker uses matching environment-configured bounds.

CREATE DATABASE IF NOT EXISTS nidh_m3;

CREATE TABLE IF NOT EXISTS nidh_m3.public.sensor_readings (
    sensor_id STRING NOT NULL,
    facility_id STRING NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    temp_c FLOAT8 NOT NULL,
    payload_sha256 STRING NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT sensor_readings_pk PRIMARY KEY (sensor_id, ts),
    CONSTRAINT sensor_id_synthetic CHECK (sensor_id LIKE 'SYN-SENSOR-%'),
    CONSTRAINT sensor_facility_valid CHECK (facility_id LIKE 'F%'),
    CONSTRAINT sensor_temperature_bound CHECK (temp_c BETWEEN -50 AND 80)
);

CREATE INDEX IF NOT EXISTS sensor_readings_facility_ts
ON nidh_m3.public.sensor_readings (facility_id, ts DESC);

-- "Mock SMS" means durable local log only; no phone number or external send.
CREATE TABLE IF NOT EXISTS nidh_m3.public.mock_sms_outbox (
    alert_id UUID PRIMARY KEY,
    sensor_id STRING NOT NULL,
    sensor_ts TIMESTAMPTZ NOT NULL,
    facility_id STRING NOT NULL,
    temp_c FLOAT8 NOT NULL,
    safe_min_c FLOAT8 NOT NULL,
    safe_max_c FLOAT8 NOT NULL,
    message STRING NOT NULL,
    channel STRING NOT NULL DEFAULT 'mock_sms',
    status STRING NOT NULL DEFAULT 'logged_not_sent',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT unique_mock_sensor_alert UNIQUE (sensor_id, sensor_ts),
    CONSTRAINT no_real_sms_status CHECK (channel = 'mock_sms' AND status = 'logged_not_sent')
);

CREATE TABLE IF NOT EXISTS nidh_m3.public.sensor_conflicts (
    sensor_id STRING NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    original_payload_sha256 STRING NOT NULL,
    conflicting_payload_sha256 STRING NOT NULL,
    reason STRING NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT sensor_conflicts_pk PRIMARY KEY (sensor_id, ts, conflicting_payload_sha256),
    CONSTRAINT different_sensor_payloads CHECK (
        original_payload_sha256 != conflicting_payload_sha256
    )
);

CREATE TABLE IF NOT EXISTS nidh_m3.public.sensor_rejections (
    rejection_id UUID PRIMARY KEY,
    payload_sha256 STRING NOT NULL,
    raw_message_base64 STRING NOT NULL,
    reason STRING NOT NULL,
    rejected_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

SHOW TABLES FROM nidh_m3.public;
