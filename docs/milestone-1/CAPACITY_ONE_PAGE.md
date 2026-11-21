# M1(e) — NIDH Capacity Estimate (one-page draft)

**Units:** decimal KB=1,000 B; MB=10⁶ B; GB=10⁹ B. **Given** = examiner's Part A; **Calculated** = derived arithmetic; **Assumed** = sizing-only hypothesis, not an observed benchmark.

| Input / metric | Label | Working | Result |
|---|---|---|---|
| Vaccinations/day; record size | **Given** | 500,000/day × 1 KB | **500 MB/day** (Calculated) |
| Normal vaccination ingestion | **Calculated** | 500,000 ÷ 86,400 s | **5.79/s** (paper rounds to 6/s) |
| Sensor readings/day | **Calculated** | 3,200 sensors × 1/min × 1,440 min/day | **4,608,000/day** |
| Sensor ingestion | **Calculated** | 4,608,000 ÷ 86,400 | **53.33/s** |
| Sensor raw payload | **Calculated** | 4,608,000 × 120 B | **552.96 MB/day** |
| Combined raw payload | **Calculated** | 500 + 552.96 MB | **1.05296 GB/day** |
| Campaign tablets × max batch | **Calculated** | 2,240 × 500 records | **1,120,000 maximum** (Part A approximates to 1.1m) |
| Campaign 30-min mean | **Calculated** | 1,100,000 ÷ 1,800 s | **611.1 vaccinations/s** |
| Campaign plateau and payload | **Given / Calculated** | 815/s × 1 KB | **815 kB/s**, excluding overhead |
| Linear ramp/plateau/decay* | **Calculated** | 815 × (300/2 + 900 + 600/2) | **1,100,250 records** |

* **Assumed** linear 5-minute increase, 15-minute plateau and 10-minute decrease. This explains the paper's rounded **~1.1m**, whereas 2,240 × 500 is an *upper-bound* batch total; neither exact value should silently replace the other.

**Illustrative storage-sizing scenario** (all horizons/multipliers **Assumed**, not a legal data-retention policy): 30-day *hot* operational window, three DB copies, 2× total index/WAL/metadata allowance, 30% free-disk reserve.

- **Calculated** operational payload: 1.05296 × 30 = **31.59 GB**; ×3 replicas = **94.77 GB**; ×2 overhead = **189.53 GB**; ÷0.70 utilisation = **270.76 GB provisioned across three nodes** (~90.3 GB/node if balanced).
- **Assumed** 48-hour stream retention and three replicas: 1.05296 × 2 × 3 = **6.32 GB raw stream copies**; 2× overhead and 30% reserve would imply **~18.05 GB** across broker nodes. Longer offline/replay requirements need a separate retention decision.
- **Excluded / to price in M2:** backups, archive/historical records, snapshots, alert/audit logs, network encryption, read caches, peak backlog, index growth, and cloud service costs. Historic health-data retention must follow approved policy rather than this temporary 30-day sizing assumption.

**Prototype scale (Given Annex A, not production sizing):** `k=20` candidate → E1 vaccination **611/20=30.55/s** and sensor **53/20=2.65/s**; E2 peak **815/20=40.75/s**. Three broker/database node counts and E3's 200 concurrent users **do not scale down**. Actual sustained capacity and scaling limits are **unmeasured** until M4.

**Sources:** examination Part A and Annex A [1]; technical replication/overhead assumptions require the selected M2 stack and measured capacity before acceptance.
