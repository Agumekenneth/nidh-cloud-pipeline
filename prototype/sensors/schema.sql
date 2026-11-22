-- M3 separate sensor operational schema; synthetic-only; additive.
-- Assumed alarm range is configurable in code, default 2..8 Celsius.
CREATE DATABASE IF NOT EXISTS nidh_m3;
CREATE TABLE IF NOT EXISTS nidh_m3.public.sensor_readings (
  sensor_id STRING NOT NULL CHECK (sensor_id LIKE 'SYN-%'),
  facility_id STRING NOT NULL CHECK (facility_id LIKE 'F%'),
  ts TIMESTAMPTZ NOT NULL,
  temp_c FLOAT8 NOT NULL,
  server_received_at TIMESTAMPTZ NOT NULL,
  inserted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (sensor_id, ts)
);
CREATE INDEX IF NOT EXISTS sensor_facility_ts_idx
 ON nidh_m3.public.sensor_readings (facility_id, ts DESC);
-- MOCK gateway: only SQL rows, NO external SMS service integration.
CREATE TABLE IF NOT EXISTS nidh_m3.public.mock_sms_alerts (
  alert_id UUID PRIMARY KEY,
  sensor_id STRING NOT NULL,
  facility_id STRING NOT NULL,
  reading_ts TIMESTAMPTZ NOT NULL,
  temp_c FLOAT8 NOT NULL,
  message STRING NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT unique_sensor_alert UNIQUE (sensor_id, reading_ts)
);
SHOW TABLES FROM nidh_m3.public;
