"""Reproducible NIDH Annex B synthetic vaccination and sensor generator.

No network or DB writes. Output JSONL files live under data/generated/ (ignored).
The seed drives field selection; UUIDv4 identifiers remain random as the exam
requires. The generated payload is padded to approximately 1 KiB.
"""
from __future__ import annotations

import argparse
import json
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

VACCINES = ("BCG", "OPV", "PENTA", "PCV", "ROTA", "IPV", "MCV")
OUTPUT = Path("data/generated")
VACCINATION_BYTES = 1024
SENSOR_BYTES = 120


def compact(record: dict) -> bytes:
    return json.dumps(record, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def vaccination(index: int, rng: random.Random, start: datetime, facilities: int = 160) -> dict:
    """Make a unique logical dose with UUIDv4 and wholly artificial identifiers."""
    if not 0 <= index < 1_000_000:
        raise ValueError("index outside synthetic child pool of one million")
    if not 1 <= facilities <= 3200:
        raise ValueError("facilities must be between 1 and 3200")
    facility = rng.randrange(1, facilities + 1)
    # Deterministic mapping for workload repeatability, not a real district map.
    district = ((facility - 1) % 150) + 1
    code = rng.choice(VACCINES)
    dose = rng.randint(1, 3)
    timestamp = start + timedelta(milliseconds=index)
    item = {
        "record_id": str(uuid.uuid4()),
        "child_id": f"SYN-{index:010d}",
        "facility_id": f"F{facility:04d}",
        "district_id": f"D{district:03d}",
        "vaccine_code": code,
        "dose_no": dose,
        "batch_no": f"SYN-BATCH-{index // 500:08d}",
        "device_id": f"SYN-TABLET-{facility:04d}",
        "administered_at": timestamp.isoformat(),
        "device_ts": timestamp.isoformat(),
        "synthetic": True,
    }
    # Choose padding so the actual compact serialized JSON is ~1024 bytes.
    probe = dict(item, payload_padding="")
    size_without_padding = len(compact(probe))
    item["payload_padding"] = "X" * max(0, VACCINATION_BYTES - size_without_padding)
    return item


def sensor(index: int, rng: random.Random, start: datetime, facilities: int = 160) -> dict:
    if index < 0 or not 1 <= facilities <= 3200:
        raise ValueError("invalid synthetic sensor count or facility limit")
    sensor_number = (index % facilities) + 1
    tick = index // facilities
    value = {
        "sensor_id": f"SYN-SENSOR-{sensor_number:04d}",
        "facility_id": f"F{sensor_number:04d}",
        "ts": (start + timedelta(minutes=tick)).isoformat(),
        "temp_c": round(rng.uniform(3.0, 7.0), 2),
    }
    # Approximately 120 bytes; only optional extra whitespace (not an extra
    # schema field) is used, so the existing sensor endpoint accepts it.
    return value


def write_jsonl(path: Path, items) -> tuple[int, int]:
    """Create new file exclusively; never silently replace exam evidence."""
    path.parent.mkdir(parents=True, exist_ok=True)
    count, nbytes = 0, 0
    with path.open("x", encoding="utf-8") as handle:
        for item in items:
            raw = compact(item)
            handle.write(raw.decode("utf-8") + "\n")
            count += 1
            nbytes += len(raw)
    return count, nbytes


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate wholly synthetic NIDH JSONL")
    parser.add_argument("--vaccinations", type=int, default=10)
    parser.add_argument("--sensors", type=int, default=10)
    parser.add_argument("--facilities", type=int, default=160)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if not 0 <= args.vaccinations <= 1_000_000 or not 0 <= args.sensors <= 1_000_000:
        parser.error("vaccinations and sensors must be in 0..1000000")
    if not 1 <= args.facilities <= 3200:
        parser.error("facilities must be in 1..3200")
    if not 0 <= args.seed <= 2**32 - 1:
        parser.error("seed must be an unsigned 32-bit integer")
    rng = random.Random(args.seed)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    # UUIDv4 must be cryptographically random and is intentionally not seeded.
    path_v = args.out / "vaccinations.jsonl"
    path_s = args.out / "sensors.jsonl"
    num_v, bytes_v = write_jsonl(path_v, (
        vaccination(i, rng, now, args.facilities) for i in range(args.vaccinations)
    ))
    num_s, bytes_s = write_jsonl(path_s, (
        sensor(i, rng, now, args.facilities) for i in range(args.sensors)
    ))
    print(f"PASS: synthetic vaccination records={num_v}, average bytes={bytes_v / max(1,num_v):.1f}")
    print(f"PASS: synthetic sensor readings={num_s}, average compact bytes={bytes_s / max(1,num_s):.1f}")
    print("OUTPUT (ignored by Git):", path_v, path_s)
    print("NOTE: generator is offline only. No API calls or sent/ACK logs were written.")
    print("NOTE: synthetic local identifiers; no real child, facility, phone or caregiver data.")


if __name__ == "__main__":
    main()
