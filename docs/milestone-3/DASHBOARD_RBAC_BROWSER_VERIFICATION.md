# Milestone 3 — Browser-based RBAC verification

**Date:** 2026-11-22 (EAT)  
**Branch:** `milestone-3`  
**Verification:** User-reported browser UI results from locally running FastAPI dashboard, using generated synthetic mock tokens.

## Observed results

| Role and requested scope | HTTP status | Confirmed response |
|---|---:|---|
| National analyst, national summary (district field empty) | 200 | `scope=national`, `total_vaccinations=1`, one `D001` district entry with one vaccination, `role=national_analyst`, `cache=miss` |
| District officer, assigned district `D001` | 200 | `scope=D001`, `total_vaccinations=1`, `BCG=1`, `role=district_officer`, `cache=miss` |
| District officer, unauthorized district `D002` | 403 | `District officer is restricted to assigned district` |

Actual returned request IDs for successful dashboard reads:
- National: `9cf16e9c-178a-4704-b7cc-b2730d6665c2`
- Officer D001: `f6a62c8d-c1e1-4097-a360-d3d3d0bcdea2`

An earlier HTTP 403 in the officer dashboard was reported before the user explicitly set `D001`; that earlier input scope was not established, so it is not counted as a separate verified denied-district test.

## What this establishes

- In these user-reported browser interactions, mock National Analyst credentials permitted a national summary.
- Mock District Officer credentials permitted an assigned district's vaccination summary.
- The same Officer credentials did not permit cross-district access to `D002`.

A separate live in-process API test earlier confirmed CockroachDB-backed audit writes for authorized and cross-district denied reads. This browser check did not independently query the audit table or exercise concurrent load.

## Open conditions

- Browser or API requests must use **only synthetic data and temporary mock credentials**.
- This is NOT an E3 200-virtual-user load test, not evidence for the p95<=2 s query target or 60-second end-to-end visibility, and not a production identity/TLS implementation.
- Preserve observed logs and declare significant AI assistance in the milestone's AI-use statement. The assistant transcribed the terminal/browser outputs; it did not execute these checks on the student's Mac.
