"""NIDH local-only, synthetic-only practical control dashboard.

Run from repository root using PYTHONPATH=prototype and uvicorn practical_dashboard:app.
This is a demo control panel, NOT a production data service: bind to 127.0.0.1.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse

from monitoring.snapshot import collect, DB_URL

ROOT = Path(__file__).resolve().parent.parent
HTML = Path(__file__).with_name("practical_dashboard.html")
PYTHON = str(ROOT / "prototype" / ".venv" / "bin" / "python")
API = "http://127.0.0.1:8000"
NODE_GROUPS = {
    "RabbitMQ": [f"nidh-m2-rabbitmq-rmq{i}-1" for i in (1, 2, 3)],
    "CockroachDB": [f"nidh-m2-cockroachdb-roach{i}-1" for i in (1, 2, 3)],
}
RUN_LOCK = threading.Lock()
app = FastAPI(title="NIDH Practical Dashboard", docs_url=None, redoc_url=None)


def check_local(request: Request) -> None:
    """Keep unauthenticated synthetic demo endpoints loopback-only.

    A localhost binding is required, but the host/Origin checks also defend
    against inadvertent access from a nonlocal Host or a cross-site POST.
    """
    host = request.headers.get("host", "")
    if host not in {"127.0.0.1:8002", "localhost:8002"}:
        raise HTTPException(403, "Local-only demo host")
    if request.method == "POST":
        origin = request.headers.get("origin", "")
        if origin not in {"http://127.0.0.1:8002", "http://localhost:8002"}:
            raise HTTPException(403, "Same-origin browser request required")


def run_checked(command: list[str], timeout: int) -> dict:
    env = dict(os.environ, PYTHONPATH=str(ROOT / "prototype"), NIDH_API_URL=API)
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=timeout, check=False)
        output = result.stdout[-12000:]
        return {"ok": result.returncode == 0, "exit_code": result.returncode, "output": output}
    except subprocess.TimeoutExpired:
        return {"ok": False, "exit_code": None, "output": "Timed out; check worker state and existing evidence. No data was deleted."}
    except OSError as exc:
        return {"ok": False, "exit_code": None, "output": f"Could not start command: {type(exc).__name__}"}


def node_status() -> dict:
    names = [name for values in NODE_GROUPS.values() for name in values]
    try:
        result = subprocess.run(
            ["docker", "inspect", "--format", "{{.Name}}|{{.State.Running}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}n/a{{end}}", *names],
            capture_output=True, text=True, timeout=8, check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("Container inspection unavailable")
        nodes = {}
        for line in result.stdout.splitlines():
            name, running, health = line.split("|", 2)
            nodes[name.lstrip("/")] = {"running": running == "true", "health": health}
        return {group: [{"name": name, **nodes.get(name, {"running": False, "health": "unknown"})}
                        for name in items] for group, items in NODE_GROUPS.items()}
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
        return {group: [{"name": name, "running": None, "health": "unavailable"} for name in items]
                for group, items in NODE_GROUPS.items()}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    check_local(request)
    return HTMLResponse(HTML.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


@app.get("/api/overview")
def overview(request: Request):
    check_local(request)
    snapshot = collect()  # Existing read-only monitoring integration.
    return {"snapshot": snapshot, "nodes": node_status()}


@app.get("/api/records")
def records(request: Request, district: str = "D001"):
    check_local(request)
    if not re.fullmatch(r"D(?:0[0-9]{2}|1[0-4][0-9]|150)", district) or int(district[1:]) < 1:
        raise HTTPException(422, "District must be D001–D150")
    try:
        with psycopg.connect(os.getenv("NIDH_DB_URL", DB_URL), connect_timeout=8) as connection:
            with connection.cursor() as cursor:
                cursor.execute("""SELECT vaccine_code, COUNT(*) FROM nidh_m3.public.vaccinations
                                  WHERE district_id=%s GROUP BY vaccine_code ORDER BY vaccine_code""", (district,))
                vaccine_rows = cursor.fetchall()
                cursor.execute("""SELECT outcome, COUNT(*) FROM nidh_m3.public.submission_receipts
                                  GROUP BY outcome ORDER BY outcome""")
                outcomes = cursor.fetchall()
        return {"district": district,
                "vaccines": [{"code": str(code), "count": int(count)} for code, count in vaccine_rows],
                "district_total": sum(int(row[1]) for row in vaccine_rows),
                "global_receipt_outcomes": {str(kind): int(count) for kind, count in outcomes},
                "note": "Synthetic stored-record counts, not population coverage. Receipt outcomes are global."}
    except psycopg.Error:
        raise HTTPException(503, "Database query unavailable")


@app.post("/api/demo/{action}")
def demo(action: Literal["vaccination", "sensor", "e1_plan", "e1_rehearsal", "m4_consistency", "m4_burst", "m4_read", "m4_evidence", "m4_reconcile"], request: Request):
    check_local(request)
    if not RUN_LOCK.acquire(blocking=False):
        raise HTTPException(409, "Another demonstration is already running")
    try:
        if action == "vaccination":
            return {"action": action, **run_checked([PYTHON, str(ROOT / "prototype/integration/smoke_test.py")], 75),
                    "explanation": "Three submissions test same-UUID retry and same-dose duplicate handling; checks the database."}
        if action == "sensor":
            return {"action": action, **run_checked([PYTHON, str(ROOT / "prototype/sensors/smoke_test.py")], 75),
                    "explanation": "Normal 5°C and abnormal 10°C readings, plus retry; verifies exactly one mock alert."}
        quick = {
            "m4_consistency": ("consistency", "Read-only canonical-dose and receipt integrity check; not full ACK reconciliation."),
            "m4_burst": ("burst", "Bounded 12-record E2-style micro-burst; not the scored campaign test."),
            "m4_read": ("read", "Three Read API requests with the saved analyst token used only server-side; not full E3 concurrency."),
            "m4_evidence": ("evidence", "List saved E1–E6 and D1 experiment artifacts without modifying them."),
            "m4_reconcile": ("reconcile", "Run the existing E1 UUID/ACK/SQL reconciliation against the latest complete local E1 evidence set; requires drained queues."),
        }
        if action in quick:
            check, explanation = quick[action]
            return {"action": action, **run_checked([PYTHON, str(ROOT / "prototype/m4_quick_checks.py"), check], 70),
                    "explanation": explanation}
        cmd = [PYTHON, str(ROOT / "prototype/generator/e1_load.py"),
               "--duration", "10", "--repetition", "DRY", "--batch-size", "10", "--concurrency", "4"]
        if action == "e1_rehearsal":
            cmd.append("--execute")
        return {"action": action, **run_checked(cmd, 65),
                "explanation": ("10-second E1 rehearsal using synthetic records. Writes append-only local evidence; not a scored 600-second E1 run."
                                if action == "e1_rehearsal" else "E1 dry-run workload plan; submits nothing.")}
    finally:
        RUN_LOCK.release()


@app.get("/api/experiments")
def experiments(request: Request):
    check_local(request)
    # These are explicitly archived results, NOT metrics from the present run.
    return {"status": "historical_experiment_results_not_live",
            "note": "Based on saved M4 execution report; current live status is on Overview.",
            "e1": {"run_vaccination_acknowledgements": 18330, "runs": 3,
                   "p95_ack_ms": [467.482, 1842.850, 448.376], "target_p95_ms": 500},
            "e3": {"virtual_users": 200, "requests": 5183, "successes": 705, "failures": 4478},
            "e6": {"distinct_record_ids": 1701, "accepted": 1601, "duplicates": 100,
                   "canonical_vaccinations": 1601, "checks_passed": 12},
            "disclaimer": "E2/E3 targets were not all achieved; this dashboard does not rerun the historical tests."}


# Read-only M4 evidence and instantaneous Docker resource extensions.
from dashboard_extra import saved_evidence, docker_resources

@app.get("/api/advanced/evidence")
def advanced_evidence(request: Request):
    check_local(request)
    return saved_evidence()

@app.get("/api/advanced/resources")
def advanced_resources(request: Request):
    check_local(request)
    return docker_resources()
