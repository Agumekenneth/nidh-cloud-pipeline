-- Milestone 4 optimisation: facility + district counting index.
-- Reproduce the index observed on the local nidh_m3 CockroachDB cluster.
-- Non-destructive / repeatable: the existing index is retained unchanged.
-- Run against nidh_m3 only after confirming the schema exists.
-- This file does not run automatically and does not benchmark performance.

CREATE INDEX IF NOT EXISTS vaccinations_facility_district_idx
ON nidh_m3.public.vaccinations (facility_id, district_id);

-- Inspect the index and verify that the query planner selects it.
SHOW INDEXES FROM nidh_m3.public.vaccinations;

EXPLAIN SELECT count(*)
FROM nidh_m3.public.vaccinations
WHERE facility_id = 'F0001' AND district_id = 'D001';
