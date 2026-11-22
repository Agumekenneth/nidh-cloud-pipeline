"""Offline role, audit, cache and browser tests; no running database needed."""
from fastapi.testclient import TestClient
import pytest

from ingestion.app import app
from read import api as read_api

client = TestClient(app)


@pytest.fixture(autouse=True)
def mock_tokens(monkeypatch):
    monkeypatch.setenv("NIDH_ANALYST_TOKEN", "SYN-test-analyst-secret-00001")
    monkeypatch.setenv("NIDH_OFFICER_TOKEN", "SYN-test-officer-secret-00002")
    monkeypatch.setenv("NIDH_OFFICER_DISTRICT", "D001")
    read_api.CACHE.clear()


def test_no_token_is_denied():
    assert client.get("/v1/reads/summary").status_code == 401


def test_invalid_token_is_denied():
    assert client.get("/v1/reads/summary", headers={
        "X-NIDH-Token": "wrong"
    }).status_code == 401


def test_officer_summary_scope_is_always_assigned_district(monkeypatch):
    observed = []
    monkeypatch.setattr(read_api, "compute_summary", lambda district: {
        "scope": district, "total_vaccinations": 3, "vaccines": []
    })
    monkeypatch.setattr(read_api, "audit",
        lambda principal, scope, resource, outcome, request_id:
            observed.append((principal.role, scope, resource, outcome)))
    r = client.get("/v1/reads/summary", headers={
        "X-NIDH-Token": "SYN-test-officer-secret-00002"
    })
    assert r.status_code == 200, r.text
    assert r.json()["scope"] == "D001"
    assert r.json()["role"] == "district_officer"
    assert observed == [("district_officer", "D001", "summary", "allowed")]


def test_officer_forbidden_other_district_is_audited(monkeypatch):
    observed = []
    monkeypatch.setattr(read_api, "audit",
        lambda principal, scope, resource, outcome, request_id:
            observed.append((scope, outcome)))
    r = client.get("/v1/reads/districts/D002", headers={
        "X-NIDH-Token": "SYN-test-officer-secret-00002"
    })
    assert r.status_code == 403
    assert observed == [("D002", "denied")]


def test_analyst_can_read_national_aggregates(monkeypatch):
    observed = []
    monkeypatch.setattr(read_api, "compute_summary", lambda district: {
        "scope": "national", "total_vaccinations": 8, "districts": [
            {"district_id": "D001", "vaccinations": 8}
        ]
    })
    monkeypatch.setattr(read_api, "audit",
        lambda principal, scope, resource, outcome, request_id:
            observed.append((principal.role, scope, outcome)))
    r = client.get("/v1/reads/summary", headers={
        "X-NIDH-Token": "SYN-test-analyst-secret-00001"
    })
    assert r.status_code == 200
    assert r.json()["scope"] == "national"
    assert observed == [("national_analyst", "national", "allowed")]


def test_cached_result_still_generates_audit_per_request(monkeypatch):
    count = {"query": 0, "audits": 0}

    def compute(district):
        count["query"] += 1
        return {"scope": district, "total_vaccinations": 2, "vaccines": []}

    def audit(*args):
        count["audits"] += 1

    monkeypatch.setattr(read_api, "compute_summary", compute)
    monkeypatch.setattr(read_api, "audit", audit)
    h = {"X-NIDH-Token": "SYN-test-officer-secret-00002"}
    first = client.get("/v1/reads/summary", headers=h)
    second = client.get("/v1/reads/summary", headers=h)
    assert first.status_code == second.status_code == 200
    assert first.json()["cache"] == "miss"
    assert second.json()["cache"] == "hit"
    assert count == {"query": 1, "audits": 2}


def test_cache_never_bypasses_district_restriction(monkeypatch):
    monkeypatch.setattr(read_api, "compute_summary", lambda district: {
        "scope": district, "total_vaccinations": 1, "vaccines": []
    })
    monkeypatch.setattr(read_api, "audit", lambda *args: None)
    analyst = {"X-NIDH-Token": "SYN-test-analyst-secret-00001"}
    officer = {"X-NIDH-Token": "SYN-test-officer-secret-00002"}
    assert client.get("/v1/reads/districts/D002", headers=analyst).status_code == 200
    assert client.get("/v1/reads/districts/D002", headers=officer).status_code == 403


def test_dashboard_serves_synthetic_notice():
    r = client.get("/dashboard")
    assert r.status_code == 200
    assert "Synthetic-only" in r.text
    assert "password" in r.text


def test_officer_not_allowed_outside_range(monkeypatch):
    monkeypatch.setattr(read_api, "audit", lambda *args: None)
    r = client.get("/v1/reads/districts/D151", headers={
        "X-NIDH-Token": "SYN-test-officer-secret-00002"
    })
    assert r.status_code == 422
