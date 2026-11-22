#!/usr/bin/env python3
"""Provision an isolated M3 RabbitMQ topology without changing M2 queues.

M3 exchange: nidh.m3.vaccination.partitions
M3 queues:   nidh.m3.vaccination.p0, p1, p2

Each queue is a durable quorum queue initially assigned three members. RabbitMQ
management API properties confirm declarations, but the student must additionally
check effective replica membership with rabbitmq-queues quorum_status.

This script does NOT publish or consume messages. Safe to rerun if the topology
has not been changed by another actor.
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT / "experiments" / "m2-rabbitmq" / ".env"
API_URL = "http://127.0.0.1:15682/api"
VHOST = quote("/", safe="")
EXCHANGE = "nidh.m3.vaccination.partitions"
QUEUES = tuple(f"nidh.m3.vaccination.p{i}" for i in range(3))
EXPECTED_NODES = {"rabbit@rmq1", "rabbit@rmq2", "rabbit@rmq3"}


def credentials() -> tuple[str, str]:
    if not ENV_FILE.is_file():
        raise RuntimeError("RabbitMQ local .env is missing; do not commit credentials")
    values: dict[str, str] = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#") or "=" not in entry:
            continue
        name, value = entry.split("=", 1)
        values[name.strip()] = value.strip().strip("'").strip('"')
    username = values.get("NIDH_RMQ_USER")
    password = values.get("NIDH_RMQ_PASSWORD")
    if not username or not password:
        raise RuntimeError("NIDH_RMQ_USER or NIDH_RMQ_PASSWORD missing in local .env")
    return username, password


def make_api_request(method: str, url_path: str, token: str, payload: dict | None = None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        API_URL + url_path,
        data=body,
        method=method,
        headers={
            "Authorization": "Basic " + token,
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=15) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else None
    except HTTPError as exc:
        # Do not display authorization headers or passwords.
        raise RuntimeError(f"RabbitMQ API {method} {url_path} returned HTTP {exc.code}") from exc
    except URLError as exc:
        raise RuntimeError("Cannot connect to RabbitMQ management at 127.0.0.1:15682") from exc


def main() -> int:
    user, password = credentials()
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    call = lambda method, path, payload=None: make_api_request(method, path, token, payload)

    nodes = call("GET", "/nodes")
    running = {node.get("name") for node in nodes if node.get("running") is True}
    if running != EXPECTED_NODES:
        raise RuntimeError(
            f"Need three running RabbitMQ nodes; observed {sorted(running)}. "
            "Check broker container health before retrying."
        )

    exchange_route = f"/exchanges/{VHOST}/{quote(EXCHANGE, safe='')}"
    call("PUT", exchange_route, {
        "type": "x-modulus-hash",
        "durable": True,
        "auto_delete": False,
        "internal": False,
        "arguments": {},
    })

    exchange_data = call("GET", exchange_route)
    if exchange_data.get("type") != "x-modulus-hash" or not exchange_data.get("durable"):
        raise RuntimeError("M3 exchange type/durability mismatch")

    for queue in QUEUES:
        encoded_queue = quote(queue, safe="")
        path = f"/queues/{VHOST}/{encoded_queue}"
        call("PUT", path, {
            "durable": True,
            "auto_delete": False,
            "arguments": {
                "x-queue-type": "quorum",
                "x-quorum-initial-group-size": 3,
            },
        })
        call(
            "POST",
            f"/bindings/{VHOST}/e/{quote(EXCHANGE, safe='')}/q/{encoded_queue}",
            {"routing_key": "", "arguments": {}},
        )

        data = call("GET", path)
        args = data.get("arguments", {})
        if (
            data.get("type") != "quorum"
            or data.get("durable") is not True
            or args.get("x-quorum-initial-group-size") != 3
        ):
            raise RuntimeError(f"{queue}: expected durable 3-member quorum queue")
        bindings = call(
            "GET",
            f"/bindings/{VHOST}/e/{quote(EXCHANGE, safe='')}/q/{encoded_queue}",
        )
        if not any(binding.get("source") == EXCHANGE for binding in bindings):
            raise RuntimeError(f"{queue}: missing M3 exchange binding")

    all_bindings = call(
        "GET", f"/exchanges/{VHOST}/{quote(EXCHANGE, safe='')}/bindings/source"
    )
    destinations = {
        item.get("destination") for item in all_bindings
        if item.get("destination_type") == "queue"
    }
    if destinations != set(QUEUES):
        raise RuntimeError(
            f"M3 exchange has unexpected bound queues: {sorted(destinations)}"
        )

    print("PASS: three RabbitMQ nodes running")
    print(f"PASS: durable x-modulus-hash exchange: {EXCHANGE}")
    for queue in QUEUES:
        print(f"PASS: declared durable quorum queue and binding: {queue}")
    print("M2 queues are untouched; this script neither publishes nor consumes.")
    print("REQUIRED: confirm all three live voters for each M3 queue:")
    for queue in QUEUES:
        print(
            "  docker compose -f experiments/m2-rabbitmq/compose.yaml "
            f"exec rmq1 rabbitmq-queues quorum_status --vhost / {queue}"
        )
    print("NOTE: declaration alone does not prove live quorum replica membership.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as error:
        print(f"SETUP FAILED: {error}", file=sys.stderr)
        sys.exit(1)
