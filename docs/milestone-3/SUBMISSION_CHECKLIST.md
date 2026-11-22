# Milestone 3 — Submission and Recording Checklist

**Course:** DSC3219 — Cloud and Distributed Systems  
**Project:** National Immunization Data Hub (NIDH)  
**Prepared:** 2026-11-22  
**Status:** Submission not yet complete; do not tag as final yet.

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
- [ ] Student reviews AI-use declaration and contribution log for accurate disclosure, authorship attribution and any institution-required format.
- [ ] Check CockroachDB licence status privately and whether academic Enterprise Free eligibility/grace rules affect exam tests; do **not** commit licence keys.
- [ ] Check licence notices of redistributed dependencies as applicable; `THIRD_PARTY.md` is **not** a complete SBOM or legal certification.
- [ ] Record and review demonstration **no longer than five minutes**, with synthetic data only; avoid exposed credentials.
- [ ] Check the actual examination submission portal/instructions for required filenames, formats, deadlines and artifacts.
- [ ] Ensure final source and documentary evidence have been committed and synchronized; keep raw logs, secrets and real data out of Git.
- [ ] Only then create and push the `m3-prototype` tag pointing to the reviewed final commit.
- [ ] Submit the required artifacts and confirm acceptance/upload receipt.

## Scope boundaries
Milestone 4 E1–E6 tests, the prescribed 20 acknowledged-hard-kill D1 trials, and full Annex C reconciliation are not satisfied by these M3 checks. Do not describe the unplanned RabbitMQ OOM recovery as a controlled fault trial.

## Final tag — commands to run **after** all gates above pass
```bash
git status --short --branch
git pull --ff-only origin milestone-3
git tag -a m3-prototype -m "Milestone 3 finalized and demonstrated"
git push origin m3-prototype
```
If the tag already exists, inspect it rather than force-changing or recreating it.
