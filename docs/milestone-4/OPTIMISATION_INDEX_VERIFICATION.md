# Milestone 4 — Facility query index verification

**Date:** 23 November 2026  
**Environment:** local CockroachDB v26.2.12, `nidh_m3`, container `nidh-m2-cockroachdb-roach1-1`  
**Status:** live index and query-plan selection confirmed; a **new 12+12-repetition read-only SQL access-path benchmark was executed locally on 23 Nov 2026** and its summary supplied by the student. The raw JSON remains local, not independently reviewed through GitHub.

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

**New student-executed benchmark (23 November 2026):** a read-only Python/psycopg script issued identical count queries with `(facility_id, district_id) = ('F0001', 'D001')`, alternating query order, with **12 repetitions for each access path**. Both paths were warmed with an initial successful query before timing. The `indexed` path forced `vaccinations_facility_district_idx`; the comparison path forced the `vaccinations_pkey` primary index. Python `time.perf_counter()` measured elapsed client request time including network/driver overhead. The script's reported p95 used the element at `min(n-1, int(0.95*n))` in the sorted sample values, i.e. the maximum of 12 observations; this is **not a robust estimate of the population p95**.

| Reported measurement | Secondary index | Forced primary-index scan |
|---|---:|---:|
| Samples | 12 | 12 |
| Median client-observed latency | **44.255 ms** | **3,037.934 ms** |
| Script-reported p95 (12-sample max) | **455.762 ms** | **4,673.715 ms** |

**Calculated:** `3037.934 / 44.255 ≈ 68.65×` median latency ratio and `100 × (1 − 44.255 / 3037.934) ≈ 98.54%` lower median. These measurements compare two access paths **on the same currently indexed database**; they are **not** evidence that the unindexed historical database achieved the primary-scan timing, and do **not** measure full dashboard response times. The original earlier **432.576 ms vs 7.270 ms** figures were not found in the log-name/text search and remain **unverified**; do not substitute them for this new experiment.

**Raw evidence location on the student's Mac:** `evidence/raw/m4-optimisation-verification/benchmark.json`, containing the experiment timestamp, query parameters, summaries and **24 raw sample entries**. This file was confirmed by the student's terminal output, but was **not accessed or uploaded via the GitHub connection**. Keep it with the assessment evidence; confirm it matches this summary before submission. The E3 200-user read outcome is still **13.602% successful** in the original concurrent workload; no post-index E3 retest was performed.

**Verification completed:** index present, representative indexed query plan selected, idempotent migration committed, and 12+12 repeated SQL access-path observations reported with a local raw JSON artifact. **Remaining for documentation:** student review/archive the original JSON and ensure the AI-use declaration is included. Do not claim an historical before-index or full-dashboard speedup; further experiments are optional unless specifically required by the examiner.

## AI-use and provenance

OpenAI ChatGPT assisted in identifying the missing version-controlled index definition and drafting this reproduction/verification note on 23 November 2026. The student ran the SQL inspection and supplied the output. The student must verify the document against saved terminal evidence and declare this assistance in the Milestone 4 submission. Primary sources: the local CockroachDB `SHOW INDEXES` and `EXPLAIN` outputs, and the repository read endpoint; these observations are not external citations or independent benchmarks.
