"""E2 planning checks; no network or Docker required."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from generator.e2_load import (
    CAMPAIGN_COUNT, COUNTS, DURATIONS, K, PLATEAU, RATE,
    campaign_deadline, campaign_fraction,
)


def test_scaled_annex_a_targets():
    assert K == 20
    assert PLATEAU == pytest.approx(40.75)
    assert DURATIONS["campaign"] == 1800
    assert CAMPAIGN_COUNT == 55000
    assert COUNTS["stress2"] == 24450
    assert COUNTS["stress3"] == 36675
    assert RATE["stress2"] == pytest.approx(81.5)
    assert RATE["stress3"] == pytest.approx(122.25)


def test_campaign_boundaries_and_inverse():
    assert campaign_fraction(0) == pytest.approx(0)
    assert campaign_fraction(300) == pytest.approx(1 / 9)
    assert campaign_fraction(1200) == pytest.approx(7 / 9)
    assert campaign_fraction(1800) == pytest.approx(1)
    assert campaign_deadline(CAMPAIGN_COUNT) == pytest.approx(1800)
    times = [campaign_deadline(i) for i in (1, 100, 6000, 55000)]
    assert times == sorted(times)
    for i in (1, 100, 6000, 28000, 50000, 55000):
        assert campaign_fraction(campaign_deadline(i)) == pytest.approx(i / CAMPAIGN_COUNT)


def runner(*args: str):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    return subprocess.run(
        [sys.executable, "-m", "generator.e2_load", *args],
        capture_output=True, text=True, timeout=20, env=env,
    )


def test_dry_run_produces_no_writes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    r = runner()
    assert r.returncode == 0, r.stderr
    assert "DRY RUN" in r.stdout
    assert '"planned_vaccinations": 55000' in r.stdout
    assert not (tmp_path / "evidence").exists()


def test_rejects_remote_api():
    assert runner("--api", "https://external.invalid").returncode != 0


def test_rejects_oversized_queue_guard():
    assert runner("--max-queue", "999999").returncode != 0


def test_stress_dry_run():
    r = runner("--phase", "stress3")
    assert r.returncode == 0
    assert '"planned_vaccinations": 36675' in r.stdout


def test_rejects_stress_rehearsal():
    assert runner("--phase", "stress2", "--rehearsal").returncode != 0
