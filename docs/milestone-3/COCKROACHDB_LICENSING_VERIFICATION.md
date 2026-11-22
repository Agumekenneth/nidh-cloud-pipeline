# CockroachDB v26.2.12 — licensing and exam citation verification

**NIDH DSC3219 Milestone 3 | 2026-11-22**  
**Status:** Official vendor terms verified; student confirmed `NOT CONFIGURED` for the current cluster's licence setting on 2026-11-22. This is a source-backed technical note, not a legal opinion.

## Findings and evidence types

| Claim | Finding | Evidence classification |
|---|---|---|
| Installed database build | CockroachDB v26.2.12, three available/live nodes (student CLI output) | **Measured / observed** |
| Source/licensing regime | v24.3 and later versions are distributed under CockroachDB Software License (CSL); v26.2.12 falls in this range [2] | **Documented vendor fact** |
| Grace period | A multi-node self-hosted cluster without a licence key gets a 7-day grace period after initialization; subsequent throttling limits concurrent open SQL transactions to five [2] | **Documented vendor fact** |
| Non-commercial academic work | Cockroach Labs recommends obtaining Enterprise Free for academic research [2] | **Documented vendor recommendation**, not proof of eligibility |
| Free/trial telemetry | Telemetry requirements and expiry rules may affect throttling [2] | **Documented vendor fact** |
| NIDH licence currently configured and valid | Student's safe local check returned `NOT CONFIGURED` on 2026-11-22; no Enterprise licence key is configured. Eligibility for Enterprise Free and effective throttling status remain unverified. | **Measured / observed configuration; entitlement not verified** |

## Private local configuration check — safe output only

The vendor's published verification SQL is `SHOW CLUSTER SETTING enterprise.license;` [2], which **prints the licence value**. Do not paste or screenshot that raw value. Instead, from the repository root run the wrapper below: it captures the SQL output locally and prints only whether any key was configured.

```bash
python - <<'PY'
import csv
import io
import subprocess

cmd = [
    "docker", "exec", "nidh-m2-cockroachdb-roach1-1",
    "cockroach", "sql", "--insecure", "--host=roach1:26257",
    "--format=csv", "--execute=SHOW CLUSTER SETTING enterprise.license",
]
result = subprocess.run(cmd, capture_output=True, text=True)
if result.returncode:
    print("License inspection failed. Review errors privately; do not share secrets.")
else:
    rows = list(csv.reader(io.StringIO(result.stdout)))
    if len(rows) < 2:
        print("License configuration: INCONCLUSIVE")
    else:
        print("License configuration:", "CONFIGURED" if rows[1] and rows[1][0].strip() else "NOT CONFIGURED")
PY
```

**Interpretation:** CONFIGURED means there is a nonempty licence setting, **not** that the licence is valid, unexpired or suitable for academic use. NOT CONFIGURED means no key was returned; do not claim licence compliance. For expiry/eligibility, inspect the local DB Console or the CockroachDB Cloud Enterprise Licenses area privately and avoid disclosing keys [2].

## Examination compliance

According to the original university paper [1], Milestone 3 requires `CONTRIBUTIONS.md` and `THIRD_PARTY.md` with sourced/licensed third-party material. Part C requires every significant AI use declared with each affected submission; AI answers are not authorities and underlying sources must be cited using IEEE style. The Milestone 5 final report must use IEEE referencing, Trebuchet MS 12 pt, 1.5 spacing and justified alignment. Technological figures presented as documentation/benchmarks in Milestone 2 must also be IEEE cited. Avoid inventing a minimum reference count: the paper does not state one.

## References (IEEE style)

[1] Uganda Christian University, *DSC3219 Cloud and Distributed Systems: Advent 2026 Examination*, Parts A–C and Annexes A–C, 2026. Examination paper supplied by student.

[2] Cockroach Labs, “Licensing FAQs,” *CockroachDB v26.2 Documentation*. [Online]. Available: https://www.cockroachlabs.com/docs/v26.2/licensing-faqs. [Accessed: Nov. 22, 2026].

[3] Cockroach Labs, “CockroachDB Software License,” *Cockroach Labs*. [Online]. Available: https://github.com/cockroachdb/cockroach/blob/master/LICENSE. [Accessed: Nov. 22, 2026]. **Note:** The version-specific official Licensing FAQs [2] are controlling for the v26.2.12 licensing classification; repository HEAD licence files can change and should not be treated as proof of the exact image's embedded notices.

For the final report, allocate numerical IEEE references consistently by first citation rather than assuming these local [1]–[3] numbers remain the final report's numbering.

## Student-observed licence inspection outcome (2026-11-22)

The student ran the safe Python wrapper for `SHOW CLUSTER SETTING enterprise.license` against the existing three-node cluster, and shared only `License configuration: NOT CONFIGURED`. **No raw licence secret was displayed or stored.** The cluster was previously observed live and functional, but that does not demonstrate ongoing licence entitlement or exclude post-grace throttling. Before Milestone 4 benchmark runs, review vendor Enterprise Free academic eligibility and obtain/configure an appropriate key if required, using vendor documentation; then privately verify active licence status and expiry. Do not publish keys or screenshots exposing them. The existing `m3-prototype` tag is not modified by this documentation update.
