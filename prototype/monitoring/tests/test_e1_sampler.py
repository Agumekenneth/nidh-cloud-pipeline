"""Offline E1 monitoring unit tests. No Docker, network, or database access."""
from __future__ import annotations

import json

import pytest

from monitoring import e1_sampler


def test_scopes_to_six_nidh_nodes():
    assert len(e1_sampler.NODES) == 6
    assert set(e1_sampler.NODES) == {
        f"nidh-m2-{project}-{kind}{n}-1"
        for project, kind in (("rabbitmq", "rmq"), ("cockroachdb", "roach"))
        for n in (1, 2, 3)
    }


def test_container_stats_are_parsed_without_leaking_full_docker_output(monkeypatch):
    class Result:
        returncode = 0
        stdout = "\n".join(json.dumps({
            "Name": name, "CPUPerc": "1.00%", "MemUsage": "10MiB / 1GiB",
            "MemPerc": "1.00%", "NetIO": "1kB / 1kB", "BlockIO": "0B / 0B"
        }) for name in e1_sampler.NODES)

    def fake_run(cmd, **kwargs):
        assert cmd[:3] == ["docker", "stats", "--no-stream"]
        assert set(cmd[5:]) == set(e1_sampler.NODES)
        return Result()
    monkeypatch.setattr(e1_sampler.subprocess, "run", fake_run)
    result = e1_sampler.docker_stats()
    assert len(result) == 6
    assert all(v["cpu_percent"] == "1.00%" for v in result.values())


def test_capture_retains_source_errors(monkeypatch):
    monkeypatch.setattr(e1_sampler, "docker_stats", lambda: {"node": {}})
    monkeypatch.setattr(e1_sampler, "collect", lambda: {
        "components": {"api": {"request_count": 2}},
        "errors": {"rabbitmq_m3_queues": "RuntimeError"}
    })
    value = e1_sampler.capture()
    assert value["data"]["api"]["request_count"] == 2
    assert value["errors"] == {"rabbitmq_m3_queues": "RuntimeError"}


def test_rejects_output_outside_evidence(tmp_path):
    with pytest.raises(ValueError, match="evidence/raw"):
        e1_sampler.sample_loop(5, 5, tmp_path / "bad.jsonl")
