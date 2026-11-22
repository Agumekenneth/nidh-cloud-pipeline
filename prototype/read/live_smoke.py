"""Live CockroachDB-backed, in-process HTTP read-access smoke test.

Uses FastAPI TestClient to exercise REAL API routing, authorization, cache
and SQL audit writes, while accessing the existing local nidh_m3 database.
Mock tokens are randomly generated INSIDE this process; nothing is printed
or committed. Uvicorn need not run for this test.

Run from repo root with prototype/.venv activated:
  PYTHONPATH=prototype python prototype/read/live_smoke.py

Unlike unit tests, this writes audit rows to the real synthetic local DB.
It does not modify vaccination/sensor records or Docker volumes.
"""
from __future__ import annotations

import os
import secrets
import sys
import uuid

import psycopg
from fastapi.testclient import TestClient

# Credentials apply only to this process and are never displayed.
os.environ["NIDH_ANALYST_TOKEN"] = "SYN-" + secrets.token_hex(24)
os.environ["NIDH_OFFICER_TOKEN"] = "SYN-" + secrets.token_hex(24)
os.environ["NIDH_OFFICER_DISTRICT"] = "D001"

from ingestion.app import app  # noqa: E402
from read.api import CACHE  # noqa: E402

DB_URL = os.getenv(
    "NIDH_DB_URL",
    "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable",
)


def audits_for(request_ids: list[str]):
    with psycopg.connect(DB_URL, connect_timeout=8) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT request_id, role, scope, outcome
                   FROM nidh_m3.public.read_audit
                   WHERE request_id = ANY(%s)""",
                ([uuid.UUID(rid) for rid in request_ids],),
            )
            return cur.fetchall()


def denied_count() -> int:
    with psycopg.connect(DB_URL, connect_timeout=8) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT count(*) FROM nidh_m3.public.read_audit
                   WHERE role='district_officer' AND scope='D002'
                         AND resource='district_summary'
                         AND outcome='denied'"""
            )
            return int(cur.fetchone()[0])


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print("PASS: " + message)


def main() -> int:
    CACHE.clear()
    client = TestClient(app)
    analyst = {"X-NIDH-Token": os.environ["NIDH_ANALYST_TOKEN"]}
    officer = {"X-NIDH-Token": os.environ["NIDH_OFFICER_TOKEN"]}
    try:
        baseline_denied = denied_count()
        no_token = client.get("/v1/reads/summary")
        check(no_token.status_code == 401, "missing mock token denied (HTTP 401)")

        national = client.get("/v1/reads/summary", headers=analyst)
        check(national.status_code == 200, "national analyst allowed")
        national_data = national.json()
        check(national_data["scope"] == "national", "national analyst receives national scope")

        first = client.get("/v1/reads/summary", headers=officer)
        second = client.get("/v1/reads/summary", headers=officer)
        check(first.status_code == second.status_code == 200, "assigned district officer allowed")
        check(first.json()["scope"] == second.json()["scope"] == "D001", "officer data restricted to D001")
        check(first.json()["cache"] == "miss" and second.json()["cache"] == "hit", "officer repeat query served from cache")

        other = client.get("/v1/reads/districts/D002", headers=officer)
        check(other.status_code == 403, "officer denied other district (HTTP 403)")

        ids = [
            national_data["request_id"],
            first.json()["request_id"],
            second.json()["request_id"],
        ]
        events = audits_for(ids)
        check(
            len(events) == 3
            and {str(row[0]) for row in events} == set(ids)
            and all(row[3] == "allowed" for row in events),
            "all three authorized reads durably audited, including cache hit",
        )
        check(
            denied_count() == baseline_denied + 1,
            "cross-district denial durably audited",
        )
        check(
            isinstance(national_data.get("total_vaccinations"), int),
            "national count returned from live CockroachDB",
        )
        print("PASS: M3 read API -> authorized cached SQL summaries -> durable read audit")
        print("LIMIT: local in-process HTTP test; not dashboard browser or E3 load test.")
        return 0
    except (psycopg.Error, AssertionError, KeyError, ValueError) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
