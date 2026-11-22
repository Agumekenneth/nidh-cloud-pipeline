# Milestone 3 — Submission and Recording Checklist

**Course:** DSC3219 — Cloud and Distributed Systems  
**Project:** National Immunization Data Hub (NIDH)  
**Prepared:** 2026-11-22  
**Status:** Documentation reviewed 2026-11-22; annotated tag `m3-prototype` has been published. Student attestation, demonstration and examination upload remain pending.

## Verified from student's 2026-11-22 terminal observations
- [x] Python environment: `python -m pip check` — no broken requirements.
- [x] Docker Compose version: `v2.31.0-desktop.2`; RabbitMQ and CockroachDB image digests captured in `THIRD_PARTY.md`.
- [x] RabbitMQ: three healthy cluster nodes, no reported alarms or network partitions.
- [x] CockroachDB: three nodes `is_available=true` and `is_live=true`.
- [x] Four M3 quorum queues: three voting/online members and one leader per queue.
- [x] `bash -n prototype/start_m3.sh` and read-only `status` completed successfully.
- [x] FastAPI responding at localhost:8000.
- [x] Controlled synthetic vaccination smoke: three publisher confirms; one canonical vaccination; two distinct receipts; same UUID replay without extra receipt.

## Existing documentation and historical evidence
- [x] Prototype README and M3 evidence documents present.
- [x] Previous offline suite recorded 57 passing tests.
- [x] Previous controlled submission reconciliation documented 10/10 ACKed UUIDs matched committed receipts.
- [x] Draft AI-use declaration and contribution log prepared.
- [x] Five-minute demonstration outline prepared in `docs/milestone-3/DEMO_GUIDE.md`.

## Before submission — human actions or outstanding verification
- [x] Student confirmed review of the AI-use declaration, contribution log and project documents in conversation on 2026-11-22; this records the student's confirmation, not an independently signed attestation.
- [ ] Check CockroachDB licence status privately and whether academic Enterprise Free eligibility/grace rules affect exam tests; do **not** commit licence keys. Official terms and safe inspection procedure are documented in `docs/milestone-3/COCKROACHDB_LICENSING_VERIFICATION.md`; runtime licence status remains unverified.
- [ ] Check licence notices of redistributed dependencies as applicable; `THIRD_PARTY.md` is **not** a complete SBOM or legal certification.
- [ ] Record and review demonstration **no longer than five minutes**, with synthetic data only; avoid exposed credentials.
- [ ] Check the actual examination submission portal/instructions for required filenames, formats, deadlines and artifacts.
- [ ] Ensure final source and documentary evidence have been committed and synchronized; keep raw logs, secrets and real data out of Git.
- [x] Annotated `m3-prototype` tag created and pushed by student on 2026-11-22 (before video recording). Do not move this existing tag. Any post-tag updates on `milestone-3` are not contained in the tag.
- [ ] Submit the required artifacts and confirm acceptance/upload receipt.

## Scope boundaries
Milestone 4 E1–E6 tests, the prescribed 20 acknowledged-hard-kill D1 trials, and full Annex C reconciliation are not satisfied by these M3 checks. Do not describe the unplanned RabbitMQ OOM recovery as a controlled fault trial.

## Existing tag and post-tag updates

The student has already published `m3-prototype` to GitHub. Do not recreate, overwrite, or force-move the published tag. Documentation corrections made after tag creation exist on the `milestone-3` branch only. Before formal examination submission, decide which revision is required by the instructions and clearly identify the tagged prototype and any later documentary addendum.

Read-only inspection commands:

```bash
git fetch origin milestone-3 --tags
git show --no-patch --format=fuller m3-prototype
git log -1 --oneline origin/milestone-3
```


## IEEE references and actual exam requirements (2026-11-22 review)

The original DSC3219 examination paper requires IEEE referencing for the Milestone 5 report, IEEE citations for vendor benchmark/documentation numbers used in Milestone 2, and IEEE underlying-source citations rather than citations to AI-generated answers in submissions. Part B M3 explicitly specifies root-level `CONTRIBUTIONS.md` and `THIRD_PARTY.md`; both already exist in the repository. Source: university's DSC3219 Advent 2026 examination, Parts B and C. Do not infer any minimum bibliography length from the paper. The separate CockroachDB licensing note includes authoritative vendor references in IEEE style.
