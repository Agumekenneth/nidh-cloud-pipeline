# Milestone 4 — Facility query index verification

**Date:** 23 November 2026  
**Environment:** local CockroachDB v26.2.12, `nidh_m3`, container `nidh-m2-cockroachdb-roach1-1`  
**Status:** live index existence and representative query-plan selection **verified**; full before/after latency benchmark **not independently reproduced from raw logs**.

## Index and implementation

The student ran `SHOW INDEXES FROM public.vaccinations;` in the existing local database. The result included **`vaccinations_facility_district_idx`**, with `facility_id ASC` as its first key and `district_id ASC` second. The index is visible and non-unique. It is **not** defined in the original `prototype/db/schema.sql` initial schema. To reproduce this modification safely in a fresh deployment, apply [`prototype/db/m4_facility_district_index.sql`](../../prototype/db/m4_facility_district_index.sql), which uses `CREATE INDEX IF NOT EXISTS`. Running the migration is a separate, explicit operator action; committing it does not change the database.

The facility read endpoint in `prototype/read/api.py` uses `WHERE facility_id=%s AND district_id=%s` for district officers; other authorized users query `WHERE facility_id=%s`. The index's leading column is suitable for both forms, but this verification tested only the two-column query.

## Read-only verification command

```bash
docker exec nidh-m2-cockroachdb-roach1-1 \
  cockroach sql --insecure --host=localhost:26257 --database=nidh_m3 \
  --execute="EXPLAIN SELECT count(*) FROM public.vaccinations WHERE facility_id='F0001' AND district_id='D001';"
```

**Observed plan (transcribed from the student's terminal):**

```text
distribution: full
• group (scalar)
│ estimated row count: 1
│
└── • scan
    estimated row count: 1,053 (0.56% of the table)
    table: vaccinations@vaccinations_facility_district_idx
    spans: [/'F0001'/'D001' - /'F0001'/'D001']
```

**Interpretation:** the optimiser chooses the facility/district secondary index for the representative query. The scan is limited by the filter-specific index span; 1,053 is a **planner estimate**, not an observed row count or latency measurement. The plan does not establish end-to-end dashboard performance.

## Performance figures and evidence boundary

The Milestone 4 results report records earlier *locally reported* direct SQL median timings **432.576 ms before / 7.270 ms after**, giving a **calculated** approximately **59.5×** improvement for that particular SQL comparison. The original raw benchmark file was not found in the evidence-path name search, so this report **does not independently corroborate the latency figures** or the exact sampling protocol. It also does not prove a 59.5× improvement for 200-user E3 traffic: the measured E3 success rate remained 13.602% in the prior unoptimised/mixed environment, and there is no verified E3 post-index rerun.

**Verification completed:** index present, indexed query plan selected, migration recorded for reproducibility. **Remaining:** preserve the actual benchmark samples or reproduce a comparable before/after SQL benchmark using repeatable query parameters, sample counts and warmup policy; separately benchmark the dashboard under concurrent load if claiming end-to-end improvement. Avoid destructive changes or re-running all E1–E6 merely to document the index.

## AI-use and provenance

OpenAI ChatGPT assisted in identifying the missing version-controlled index definition and drafting this reproduction/verification note on 23 November 2026. The student ran the SQL inspection and supplied the output. The student must verify the document against saved terminal evidence and declare this assistance in the Milestone 4 submission. Primary sources: the local CockroachDB `SHOW INDEXES` and `EXPLAIN` outputs, and the repository read endpoint; these observations are not external citations or independent benchmarks.
