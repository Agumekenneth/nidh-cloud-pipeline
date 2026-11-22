"""M3 read API: two enforced mock roles, audited reads, five-second aggregate cache.

Synthetic local prototype only. Tokens are supplied by environment variables
and must never be committed, placed in URLs, logged, or stored in browser storage.
Do not use these mock tokens with real personal or health data.

READS: CockroachDB serializable/strong SQL transaction, cache TTL <=5 seconds.
Access is checked *before* cache lookup; every authorized read is audited even
for cached hits. Denied requests from a known role are also audited.
"""
from __future__ import annotations

import os
import re
import secrets
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any

import psycopg
from fastapi import APIRouter, Header, HTTPException, Response
from fastapi.responses import HTMLResponse

router = APIRouter()
DB_URL = "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable"
DISTRICT_PATTERN = re.compile(r"^D(?:0[0-9]{2}|1[0-4][0-9]|150)$")
FACILITY_PATTERN = re.compile(r"^F[0-9]{4}$")
CACHE_TTL_SECONDS = 5.0


@dataclass(frozen=True)
class Principal:
    role: str
    district: str | None


class TTLCache:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data: dict[str, tuple[float, dict[str, Any]]] = {}

    def get(self, key: str) -> dict[str, Any] | None:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expires, value = item
            if time.monotonic() >= expires:
                del self._data[key]
                return None
            return dict(value)

    def put(self, key: str, value: dict[str, Any]) -> None:
        with self._lock:
            # Keep the demonstration cache bounded: maximum of 151 keys.
            if len(self._data) >= 151 and key not in self._data:
                self._data.clear()
            self._data[key] = (time.monotonic() + CACHE_TTL_SECONDS, dict(value))

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


CACHE = TTLCache()


def credentials_ready() -> bool:
    national = os.getenv("NIDH_ANALYST_TOKEN", "")
    officer = os.getenv("NIDH_OFFICER_TOKEN", "")
    district = os.getenv("NIDH_OFFICER_DISTRICT", "")
    return (
        len(national) >= 16
        and len(officer) >= 16
        and national != officer
        and bool(DISTRICT_PATTERN.fullmatch(district))
        and 1 <= int(district[1:]) <= 150
    )


def authenticate(token: str | None) -> Principal:
    if not credentials_ready():
        raise HTTPException(503, "Read-role mock credentials not configured")
    if not token:
        raise HTTPException(401, "X-NIDH-Token header required")
    analyst = os.environ["NIDH_ANALYST_TOKEN"]
    officer = os.environ["NIDH_OFFICER_TOKEN"]
    if secrets.compare_digest(token, analyst):
        return Principal("national_analyst", None)
    if secrets.compare_digest(token, officer):
        return Principal("district_officer", os.environ["NIDH_OFFICER_DISTRICT"])
    raise HTTPException(401, "Invalid mock read token")


def connection():
    return psycopg.connect(os.getenv("NIDH_DB_URL", DB_URL), connect_timeout=8)


def audit(principal: Principal, scope: str, resource: str, outcome: str, request_id: uuid.UUID) -> None:
    """Fail closed: no successful read if the mandatory audit cannot commit."""
    try:
        with connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO nidh_m3.public.read_audit
                       (audit_id, request_id, role, scope, resource, outcome)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (uuid.uuid4(), request_id, principal.role, scope, resource, outcome),
                )
    except psycopg.Error as exc:
        raise HTTPException(503, "Read audit datastore unavailable") from exc


def enforce_district(principal: Principal, district: str, resource: str, request_id: uuid.UUID) -> None:
    if principal.role == "district_officer" and principal.district != district:
        audit(principal, district, resource, "denied", request_id)
        raise HTTPException(403, "District officer is restricted to assigned district")


def compute_summary(district: str | None) -> dict[str, Any]:
    with connection() as conn:
        with conn.cursor() as cur:
            if district is None:
                cur.execute(
                    """SELECT district_id, count(*)
                       FROM nidh_m3.public.vaccinations
                       GROUP BY district_id ORDER BY district_id"""
                )
                rows = cur.fetchall()
                return {
                    "scope": "national",
                    "total_vaccinations": sum(int(row[1]) for row in rows),
                    "districts": [
                        {"district_id": str(row[0]), "vaccinations": int(row[1])}
                        for row in rows
                    ],
                }
            cur.execute(
                """SELECT vaccine_code, count(*)
                   FROM nidh_m3.public.vaccinations
                   WHERE district_id = %s
                   GROUP BY vaccine_code ORDER BY vaccine_code""",
                (district,),
            )
            rows = cur.fetchall()
            return {
                "scope": district,
                "total_vaccinations": sum(int(row[1]) for row in rows),
                "vaccines": [
                    {"vaccine_code": str(row[0]), "vaccinations": int(row[1])}
                    for row in rows
                ],
            }


def get_cached_summary(district: str | None) -> dict[str, Any]:
    key = "national" if district is None else f"district:{district}"
    cached = CACHE.get(key)
    if cached is not None:
        return {**cached, "cache": "hit"}
    value = compute_summary(district)
    CACHE.put(key, value)
    return {**value, "cache": "miss"}


@router.get("/v1/reads/summary")
def summary(response: Response, x_nidh_token: str | None = Header(default=None)):
    principal = authenticate(x_nidh_token)
    request_id = uuid.uuid4()
    scope = principal.district if principal.role == "district_officer" else "national"
    # Authorize before looking at the cache. Officer never sees national data.
    try:
        data = get_cached_summary(principal.district)
    except psycopg.Error as exc:
        audit(principal, scope, "summary", "error", request_id)
        raise HTTPException(503, "Read database unavailable") from exc
    audit(principal, scope, "summary", "allowed", request_id)
    response.headers["Cache-Control"] = "no-store"
    return {**data, "role": principal.role, "request_id": str(request_id)}


@router.get("/v1/reads/districts/{district}")
def district_summary(district: str, response: Response, x_nidh_token: str | None = Header(default=None)):
    principal = authenticate(x_nidh_token)
    if not DISTRICT_PATTERN.fullmatch(district) or not 1 <= int(district[1:]) <= 150:
        raise HTTPException(422, "District ID must be D001..D150")
    request_id = uuid.uuid4()
    enforce_district(principal, district, "district_summary", request_id)
    try:
        data = get_cached_summary(district)
    except psycopg.Error as exc:
        audit(principal, district, "district_summary", "error", request_id)
        raise HTTPException(503, "Read database unavailable") from exc
    audit(principal, district, "district_summary", "allowed", request_id)
    response.headers["Cache-Control"] = "no-store"
    return {**data, "role": principal.role, "request_id": str(request_id)}


@router.get("/v1/reads/facilities/{facility}")
def facility_summary(
    facility: str,
    response: Response,
    x_nidh_token: str | None = Header(default=None),
):
    principal = authenticate(x_nidh_token)
    if not FACILITY_PATTERN.fullmatch(facility) or not 1 <= int(facility[1:]) <= 3200:
        raise HTTPException(422, "Facility ID must be F0001..F3200")
    request_id = uuid.uuid4()
    scope = principal.district or "national"
    try:
        with connection() as conn:
            with conn.cursor() as cur:
                # The officer's district is enforced IN SQL, not merely after fetching.
                if principal.role == "district_officer":
                    cur.execute(
                        """SELECT count(*) FROM nidh_m3.public.vaccinations
                           WHERE facility_id=%s AND district_id=%s""",
                        (facility, principal.district),
                    )
                else:
                    cur.execute(
                        """SELECT count(*) FROM nidh_m3.public.vaccinations
                           WHERE facility_id=%s""",
                        (facility,),
                    )
                count = int(cur.fetchone()[0])
    except psycopg.Error as exc:
        audit(principal, scope, "facility_summary", "error", request_id)
        raise HTTPException(503, "Read database unavailable") from exc
    audit(principal, scope, "facility_summary", "allowed", request_id)
    response.headers["Cache-Control"] = "no-store"
    return {
        "facility_id": facility,
        "total_vaccinations": count,
        "role": principal.role,
        "scope": scope,
        "request_id": str(request_id),
    }


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NIDH — Synthetic Coverage Dashboard</title>
<style>
:root{font-family:system-ui,sans-serif;color:#172b3a;background:#f6f8fb}
body{max-width:950px;margin:2rem auto;padding:0 1rem}h1{font-size:1.5rem}
.card{background:white;border:1px solid #d9e1ea;border-radius:10px;padding:1.1rem;margin:1rem 0}
label{display:block;margin:.6rem 0}.muted{color:#52647a}
input{padding:.65rem;border:1px solid #9cabbc;border-radius:6px;width:min(95%,450px)}
button{padding:.7rem 1rem;border:0;border-radius:6px;background:#195aa0;color:white;cursor:pointer}
pre{white-space:pre-wrap;word-break:break-word}
</style></head><body>
<h1>National Immunisation Data Hub</h1>
<p class="muted">Synthetic-only Milestone 3 prototype. Coverage here means observed vaccination counts, not population coverage percentages.</p>
<div class="card"><label for="token">Mock read token (kept only in this page's memory)</label>
<input type="password" id="token" autocomplete="off" placeholder="Paste your officer or analyst token">
<label for="district">District ID (optional; D001–D150)</label>
<input id="district" maxlength="4" placeholder="D001">
<p><button id="load">Load permitted summary</button></p></div>
<div class="card"><strong>Results</strong><pre id="result">No data requested yet.</pre></div>
<script>
const token=document.getElementById('token'),district=document.getElementById('district'),
  result=document.getElementById('result');
document.getElementById('load').addEventListener('click', async ()=>{
  const d=district.value.trim().toUpperCase();
  if(d && !/^D(0[0-9]{2}|1[0-4][0-9]|150)$/.test(d)){result.textContent='Invalid district ID';return;}
  const url=d?'/v1/reads/districts/'+encodeURIComponent(d):'/v1/reads/summary';
  result.textContent='Loading...';
  try{
    const response=await fetch(url,{headers:{'X-NIDH-Token':token.value},cache:'no-store'});
    const body=await response.json();
    result.textContent=JSON.stringify({http_status:response.status,...body},null,2);
  }catch(error){result.textContent='Request failed; check the local API';}
});
</script></body></html>"""


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return DASHBOARD_HTML
