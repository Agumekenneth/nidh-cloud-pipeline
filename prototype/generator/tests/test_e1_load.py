"""Offline E1 load-runner checks; no network or Docker required."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
import os

import pytest

from generator.e1_load import (
    FACILITIES, K, SENSOR_RATE, VACCINE_RATE, percentile, planned_counts,
)


def test_annex_a_k20_scale():
    assert K == 20
    assert FACILITIES == 160
    assert VACCINE_RATE == pytest.approx(30.55)
    assert SENSOR_RATE == pytest.approx(2.65)
    assert planned_counts(600) == (18330, 1590)
    assert planned_counts(10) == (306, 26)


def test_percentiles_and_empty_sample():
    assert percentile([], .95) is None
    assert percentile([5.0], .95) == 5.0
    assert percentile([10.0, 20.0, 30.0, 40.0, 50.0], .5) == 30.0
    assert percentile([10.0, 20.0, 30.0, 40.0, 50.0], .95) == 48.0


def runner(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    return subprocess.run(
        [sys.executable, "-m", "generator.e1_load", *args],
        capture_output=True, text=True, timeout=15, env=env,
    )


def test_default_is_no_write_dry_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = runner("--duration", "10")
    assert result.returncode == 0, result.stderr
    assert "DRY RUN" in result.stdout
    assert '"planned_vaccinations": 306' in result.stdout
    assert not (tmp_path / "evidence").exists()


def test_rejects_remote_api():
    result = runner("--api", "http://example.org:8000")
    assert result.returncode != 0


def test_rejects_scored_run_without_repetition():
    result = runner("--execute")
    assert result.returncode != 0


def test_rejects_long_rehearsal():
    result = runner("--execute", "--duration", "120")
    assert result.returncode != 0


def test_rejects_oversized_batch():
    result = runner("--batch-size", "501")
    assert result.returncode != 0
