"""Non-destructively provision an independent M3 sensor quorum queue.

The queue uses RabbitMQ's default direct exchange (routing key = queue name),
so the vaccination x-modulus-hash exchange/three partitions are untouched.
Run from repository root: python prototype/sensors/setup_topology.py
"""
from __future__ import annotations
import base64
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
QUEUE = "nidh.m3.sensor.readings"
API = "http://127.0.0.1:15682/api"
ENV = ROOT / "experiments/m2-rabbitmq/.env"


def main() -> None:
    if not ENV.is_file():
        raise RuntimeError("Missing trusted local RabbitMQ .env")
    values = {}
    for raw in ENV.read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("'").strip('"')
    user, password = values.get("NIDH_RMQ_USER"), values.get("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("RabbitMQ credentials absent in .env")
    token = base64.b64encode(f"{user}:{password}".encode()).decode()

    def call(method, route, data=None):
        request = Request(
            API + route,
            method=method,
            data=None if data is None else json.dumps(data).encode(),
            headers={
                "Authorization": "Basic " + token,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        with urlopen(request, timeout=15) as response:
            raw = response.read()
            return json.loads(raw) if raw else None

    nodes = call("GET", "/nodes")
    running = {item["name"] for item in nodes if item.get("running")}
    if running != {"rabbit@rmq1", "rabbit@rmq2", "rabbit@rmq3"}:
        raise RuntimeError(f"Require all three RabbitMQ nodes; running={sorted(running)}")
    path = f"/queues/{quote('/', safe='')}/{quote(QUEUE, safe='')}"
    call("PUT", path, {
        "durable": True, "auto_delete": False,
        "arguments": {"x-queue-type": "quorum", "x-quorum-initial-group-size": 3},
    })
    detail = call("GET", path)
    if detail.get("type") != "quorum" or not detail.get("durable"):
        raise RuntimeError("Sensor queue declaration not durable quorum")
    print(f"PASS: separate sensor queue {QUEUE} declared durable quorum")
    print("CHECK LIVE VOTERS:")
    print(
        "docker compose -f experiments/m2-rabbitmq/compose.yaml exec -T rmq1 "
        f"rabbitmq-queues quorum_status --vhost / {QUEUE}"
    )
    print("No M2 or vaccination exchange/queue changed.")


if __name__ == "__main__":
    main()
