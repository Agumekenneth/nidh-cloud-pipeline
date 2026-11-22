"""Generator tests: no live dependencies, no real data."""
import json
import random
import uuid
from datetime import datetime, timezone

import pytest

from generator.generate import compact, sensor, vaccination, write_jsonl
from ingestion.app import VaccinationRecord
from sensors.api import SensorReading


@pytest.fixture
def start():
    return datetime(2026, 11, 22, 12, 0, 0, tzinfo=timezone.utc)


def test_vaccination_matches_ingestion_schema(start):
    record = vaccination(0, random.Random(42), start)
    model = VaccinationRecord.model_validate_json(compact(record))
    assert model.record_id.version == 4
    assert record["child_id"] == "SYN-0000000000"
    assert record["synthetic"] is True
    assert len(compact(record)) == 1024


def test_vaccination_stays_around_one_kilobyte(start):
    rng = random.Random(42)
    values = [vaccination(i, rng, start) for i in range(100)]
    assert all(1000 <= len(compact(item)) <= 1050 for item in values)


def test_vaccination_has_distinct_ids_and_logical_doses(start):
    rng = random.Random(21)
    data = [vaccination(i, rng, start) for i in range(100)]
    assert len({x["record_id"] for x in data}) == 100
    assert len({(x["child_id"], x["vaccine_code"], x["dose_no"]) for x in data}) == 100


def test_sensors_match_ingestion_schema(start):
    rng = random.Random(42)
    values = [sensor(i, rng, start, facilities=10) for i in range(25)]
    assert all(SensorReading.model_validate_json(compact(x)) for x in values)
    assert all(75 <= len(compact(x)) <= 130 for x in values)
    assert len({(x["sensor_id"], x["ts"]) for x in values}) == 25


def test_sensor_stream_is_separate_and_reproducible(start):
    a = sensor(10, random.Random(42), start, facilities=10)
    b = sensor(10, random.Random(42), start, facilities=10)
    assert a == b
    assert a["ts"] == start.replace(minute=1).isoformat()


def test_vaccination_requires_synthetic_pool(start):
    with pytest.raises(ValueError):
        vaccination(1_000_000, random.Random(0), start)
    with pytest.raises(ValueError):
        vaccination(-1, random.Random(0), start)


def test_jsonl_does_not_overwrite_existing_file(tmp_path, start):
    target = tmp_path / "synthetic.jsonl"
    value = vaccination(4, random.Random(1), start)
    count, total = write_jsonl(target, [value])
    assert count == 1 and total == len(compact(value))
    assert json.loads(target.read_text())["record_id"] == value["record_id"]
    with pytest.raises(FileExistsError):
        write_jsonl(target, [value])
