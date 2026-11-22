-- M3 read-access audit and coverage summary support.
-- Standalone additive migration; does not alter existing vaccination/sensor rows.
-- In production audit events need protected retention and stronger identity binding.
CREATE DATABASE IF NOT EXISTS nidh_m3;
CREATE TABLE IF NOT EXISTS nidh_m3.public.read_audit (
    audit_id UUID PRIMARY KEY,
    request_id UUID NOT NULL,
    role STRING NOT NULL CHECK (role IN ('national_analyst', 'district_officer')),
    scope STRING NOT NULL,
    resource STRING NOT NULL,
    outcome STRING NOT NULL CHECK (outcome IN ('allowed', 'denied', 'error')),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS read_audit_recent_idx
    ON nidh_m3.public.read_audit (occurred_at DESC);

-- The read API provides a five-second bounded in-process cache for aggregates.
-- No additional aggregate table is needed for this initial synthetic M3 demo.
SHOW TABLES FROM nidh_m3.public;
