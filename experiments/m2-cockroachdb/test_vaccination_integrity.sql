-- M2 CockroachDB transactional integrity pilot (synthetic IDs only).
-- Does not modify the preceding replication_probe table.
-- This tests sequential duplicate submissions, UUID idempotency, and rollback.
-- Concurrent edits, automatic retries, failover, and full Annex C reconciliation
-- remain untested. Safe to repeat with same fixed synthetic UUIDs.

CREATE DATABASE IF NOT EXISTS nidh_m2_test;

CREATE TABLE IF NOT EXISTS nidh_m2_test.public.vaccinations_m2 (
    dose_id UUID PRIMARY KEY,
    child_id STRING NOT NULL,
    vaccine_code STRING NOT NULL,
    dose_no INT NOT NULL CHECK (dose_no > 0),
    CONSTRAINT unique_logical_dose_m2 UNIQUE (child_id, vaccine_code, dose_no)
);

CREATE TABLE IF NOT EXISTS nidh_m2_test.public.submission_receipts_m2 (
    record_id UUID PRIMARY KEY,
    dose_id UUID NOT NULL REFERENCES nidh_m2_test.public.vaccinations_m2 (dose_id),
    outcome STRING NOT NULL CHECK (outcome IN ('accepted', 'duplicate'))
);

-- Accepted first submission. Vaccination and receipt commit atomically.
BEGIN;
INSERT INTO nidh_m2_test.public.vaccinations_m2 (
    dose_id, child_id, vaccine_code, dose_no
)
VALUES (
    '00000000-0000-4000-8000-000000000101',
    'SYN-CHILD-M2-001', 'BCG', 1
)
ON CONFLICT (child_id, vaccine_code, dose_no) DO NOTHING;

INSERT INTO nidh_m2_test.public.submission_receipts_m2 (
    record_id, dose_id, outcome
)
VALUES (
    '00000000-0000-4000-8000-000000000201',
    '00000000-0000-4000-8000-000000000101',
    'accepted'
)
ON CONFLICT (record_id) DO NOTHING;
COMMIT;

-- Different submission UUID targets the SAME logical vaccination.
-- The UNIQUE index prevents a second canonical vaccination row.
-- The second UUID still receives its own receipt.
BEGIN;
INSERT INTO nidh_m2_test.public.vaccinations_m2 (
    dose_id, child_id, vaccine_code, dose_no
)
VALUES (
    '00000000-0000-4000-8000-000000000102',
    'SYN-CHILD-M2-001', 'BCG', 1
)
ON CONFLICT (child_id, vaccine_code, dose_no) DO NOTHING;

INSERT INTO nidh_m2_test.public.submission_receipts_m2 (
    record_id, dose_id, outcome
)
VALUES (
    '00000000-0000-4000-8000-000000000202',
    '00000000-0000-4000-8000-000000000101',
    'duplicate'
)
ON CONFLICT (record_id) DO NOTHING;
COMMIT;

-- Repeating this receipt models a client retry of the same UUID.
-- The primary key prevents additional receipt rows.
INSERT INTO nidh_m2_test.public.submission_receipts_m2 (
    record_id, dose_id, outcome
)
VALUES (
    '00000000-0000-4000-8000-000000000202',
    '00000000-0000-4000-8000-000000000101',
    'duplicate'
)
ON CONFLICT (record_id) DO NOTHING;

-- Deliberately roll back a different dose and its receipt together.
BEGIN;
INSERT INTO nidh_m2_test.public.vaccinations_m2 (
    dose_id, child_id, vaccine_code, dose_no
)
VALUES (
    '00000000-0000-4000-8000-000000000103',
    'SYN-CHILD-ROLLBACK-001', 'BCG', 1
)
ON CONFLICT (child_id, vaccine_code, dose_no) DO NOTHING;

INSERT INTO nidh_m2_test.public.submission_receipts_m2 (
    record_id, dose_id, outcome
)
VALUES (
    '00000000-0000-4000-8000-000000000203',
    '00000000-0000-4000-8000-000000000103',
    'accepted'
)
ON CONFLICT (record_id) DO NOTHING;
ROLLBACK;

-- Expected: 1 canonical dose, 2 distinct receipts, accepted=1, duplicate=1.
SELECT
    (SELECT count(*) FROM nidh_m2_test.public.vaccinations_m2
       WHERE child_id='SYN-CHILD-M2-001') AS canonical_dose_count,
    (SELECT count(*) FROM nidh_m2_test.public.submission_receipts_m2
       WHERE record_id IN (
           '00000000-0000-4000-8000-000000000201',
           '00000000-0000-4000-8000-000000000202'
       )) AS unique_receipt_count,
    (SELECT count(*) FROM nidh_m2_test.public.submission_receipts_m2
       WHERE outcome='accepted'
         AND record_id='00000000-0000-4000-8000-000000000201') AS accepted_count,
    (SELECT count(*) FROM nidh_m2_test.public.submission_receipts_m2
       WHERE outcome='duplicate'
         AND record_id='00000000-0000-4000-8000-000000000202') AS duplicate_count;

-- Expected: zero of each; both rolled-back changes must be absent.
SELECT
    (SELECT count(*) FROM nidh_m2_test.public.vaccinations_m2
       WHERE child_id='SYN-CHILD-ROLLBACK-001') AS rolled_back_doses,
    (SELECT count(*) FROM nidh_m2_test.public.submission_receipts_m2
       WHERE record_id='00000000-0000-4000-8000-000000000203') AS rolled_back_receipts;

-- Inspect actual voting replicas for each table (may show multiple ranges).
SELECT range_id, replicas, voting_replicas, lease_holder
FROM [SHOW RANGES FROM TABLE nidh_m2_test.public.vaccinations_m2 WITH DETAILS];
SELECT range_id, replicas, voting_replicas, lease_holder
FROM [SHOW RANGES FROM TABLE nidh_m2_test.public.submission_receipts_m2 WITH DETAILS];
