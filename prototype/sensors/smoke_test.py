"""Synthetic-only sensor pipeline integration smoke test.

Requires running RabbitMQ/CockroachDB clusters, FastAPI and sensor worker.
Submits two readings (normal 5C, abnormal 10C) and repeats the abnormal
reading. Verifies exactly two sensor rows and one MOCK SMS row.
"""
from __future__ import annotations

import os
import secrets
import sys
import time
from datetime import datetime, timezone, timedelta

import httpx
import psycopg

API = os.getenv("NIDH_API_URL", "http://127.0.0.1:8000").rstrip("/")
DB_URL = os.getenv("NIDH_DB_URL", "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable")


def main() -> int:
    # Isolate test rows with a run-specific timestamp rather than deleting data.
    marker = datetime.now(timezone.utc).replace(microsecond=secrets.randbelow(1000000))
    sensor = f"SYN-SENSOR-{secrets.randbelow(3200) + 1:04d}"
    payloads = [
        {"sensor_id": sensor, "facility_id": "F0001", "ts": marker.isoformat(), "temp_c": 5.0},
        {"sensor_id": sensor, "facility_id": "F0001", "ts": (marker + timedelta(seconds=1)).isoformat(), "temp_c": 10.0},
    ]
    print(f"Sensor {sensor}, unique timestamps {payloads[0]['ts']} and {payloads[1]['ts']}")
    with httpx.Client(timeout=25) as client:
        for idx in [0, 1, 1]:
            response = client.post(API + "/v1/sensors/readings", json=payloads[idx])
            if response.status_code != 200:
                print(f"FAIL: sensor API returned {response.status_code} {response.text[:400]}")
                return 1
            if response.json().get("ack_stage") != "rabbitmq_sensor_quorum_publisher_confirm":
                print(f"FAIL: missing quorum confirmation for submission {idx}")
                return 1
            print(f"PASS: sensor publisher confirmation for reading index {idx}")

    expected_ts = [datetime.fromisoformat(item["ts"]) for item in payloads]
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        with psycopg.connect(DB_URL, connect_timeout=8) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT ts, temp_c FROM nidh_m3.public.sensor_readings
                       WHERE sensor_id=%s AND ts IN (%s, %s) ORDER BY ts""",
                    (sensor, expected_ts[0], expected_ts[1]),
                )
                readings = cur.fetchall()
                cur.execute(
                    """SELECT reading_ts, message FROM nidh_m3.public.mock_sms_alerts
                       WHERE sensor_id=%s AND reading_ts IN (%s, %s)""",
                    (sensor, expected_ts[0], expected_ts[1]),
                )
                alerts = cur.fetchall()
        if len(readings) == 2 and len(alerts) == 1:
            break
        time.sleep(0.4)
    else:
        print(f"FAIL: DB did not reach two readings/one alert. readings={readings}, alerts={alerts}")
        return 1

    if [float(row[1]) for row in readings] != [5.0, 10.0]:
        print("FAIL: unexpected sensor temperatures")
        return 1
    if alerts[0][0] != expected_ts[1] or "MOCK ONLY" not in alerts[0][1]:
        print("FAIL: sensor alert not linked to the abnormal reading or not mock-only")
        return 1
    print("PASS: persisted normal reading + abnormal reading; duplicate delivery idempotent")
    print("PASS: exactly one MOCK SMS alert, no external SMS transmission")
    print("LIMIT: sequential smoke only; not a full durability/throughput test.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
