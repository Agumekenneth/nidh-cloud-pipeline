-- M2 SINGLE NODE FAILOVER TEST: run while ONLY roach1 is stopped.
-- Use CockroachDB SQL CLI via roach2. Wholly synthetic records only.
-- Verifies existing record readability and ability to commit NEW
-- vaccination plus receipt atomically with two of three nodes up.
-- Safe to re-run with the same test IDs; does not truncate other data.

SELECT
  count(*) AS existing_canonical_dose
FROM nidh_m2_test.public.vaccinations_m2
WHERE child_id = 'SYN-CHILD-M2-001';

SELECT
  count(*) AS existing_receipts
FROM nidh_m2_test.public.submission_receipts_m2
WHERE record_id IN (
  '00000000-0000-4000-8000-000000000201',
  '00000000-0000-4000-8000-000000000202'
);

BEGIN;
INSERT INTO nidh_m2_test.public.vaccinations_m2 (
    dose_id, child_id, vaccine_code, dose_no
) VALUES (
    '00000000-0000-4000-8000-000000000301',
    'SYN-CHILD-NODE1-DOWN', 'OPV', 1
) ON CONFLICT (child_id, vaccine_code, dose_no) DO NOTHING;

INSERT INTO nidh_m2_test.public.submission_receipts_m2 (
    record_id, dose_id, outcome
) VALUES (
    '00000000-0000-4000-8000-000000000401',
    '00000000-0000-4000-8000-000000000301',
    'accepted'
) ON CONFLICT (record_id) DO NOTHING;
COMMIT;

SELECT
  (SELECT count(*) FROM nidh_m2_test.public.vaccinations_m2
     WHERE child_id='SYN-CHILD-NODE1-DOWN') AS new_dose_during_outage,
  (SELECT count(*) FROM nidh_m2_test.public.submission_receipts_m2
     WHERE record_id='00000000-0000-4000-8000-000000000401') AS new_receipt_during_outage;

-- Check actual live replica placement/lease after losing roach1.
SELECT range_id, replicas, voting_replicas, lease_holder
FROM [SHOW RANGES FROM TABLE nidh_m2_test.public.vaccinations_m2 WITH DETAILS];
