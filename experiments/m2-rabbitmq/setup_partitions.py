#!/usr/bin/env python3
"""Create and verify 3 logical vaccination partitions backed by 3-member quorum queues.

No additional Python dependencies. Local RabbitMQ management API only.
Rerunning is non-destructive when definitions are unchanged.

IMPORTANT: Creates only the prototype's vaccination topology; does not prove
publisher confirmation, replicated persistence or successful failover.
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:15682/api"
EXCHANGE = "nidh.vaccination.partitions"
QUEUES = [f"nidh.vaccination.p{i}" for i in range(3)]
VHOST = quote("/", safe="")


def credentials() -> tuple[str, str]:
    file = Path(__file__).resolve().parent / ".env"
    if not file.exists():
        raise RuntimeError("Missing local .env; use the README's credential setup first.")
    fields = {}
    for raw in file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        fields[key] = value
    user = fields.get("NIDH_RMQ_USER")
    password = fields.get("NIDH_RMQ_PASSWORD")
    if not user or not password:
        raise RuntimeError("Missing NIDH_RMQ_USER/NIDH_RMQ_PASSWORD in local .env.")
    return user, password


def main() -> int:
    user, password = credentials()
    token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")

    def api(method: str, route: str, value: dict | None = None):
        data = None if value is None else json.dumps(value).encode("utf-8")
        request = Request(
            BASE + route,
            data=data,
            method=method,
            headers={
                "Authorization": f"Basic {token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=15) as response:
                raw = response.read()
                return json.loads(raw.decode("utf-8")) if raw else None
        except HTTPError as exc:
            explanation = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"{method} {route}: HTTP {exc.code}: {explanation}") from exc
        except URLError as exc:
            raise RuntimeError(f"Cannot reach RabbitMQ API at {BASE}: {exc}") from exc

    nodes = api("GET", "/nodes")
    expected = {"rabbit@rmq1", "rabbit@rmq2", "rabbit@rmq3"}
    running = {n.get("name") for n in nodes if n.get("running")}
    if running != expected:
        raise RuntimeError(f"Expected three running cluster nodes; observed: {sorted(running)}")
    print("Preflight passed: three nodes running in one RabbitMQ cluster.")

    exchange_path = f"/exchanges/{VHOST}/{quote(EXCHANGE, safe='')}"
    api("PUT", exchange_path, {
        "type": "x-modulus-hash",
        "durable": True,
        "auto_delete": False,
        "internal": False,
        "arguments": {},
    })
    print(f"Created/verified routing exchange: {EXCHANGE} (x-modulus-hash)")

    for name in QUEUES:
        qname = quote(name, safe="")
        api("PUT", f"/queues/{VHOST}/{qname}", {
            "auto_delete": False,
            "durable": True,
            "arguments": {
                "x-queue-type": "quorum",
                "x-quorum-initial-group-size": 3,
            },
        })
        api("POST", f"/bindings/{VHOST}/e/{quote(EXCHANGE,safe='')}/q/{qname}", {
            "routing_key": "",
            "arguments": {},
        })

    # Cross-check all three queues and bindings. Replica/leader status is
    # checked authoritatively with rabbitmq-queues quorum_status afterwards.
    for i, name in enumerate(QUEUES):
        encoded = quote(name, safe="")
        details = api("GET", f"/queues/{VHOST}/{encoded}")
        assert details.get("type") == "quorum", f"{name}: incorrect queue type"
        assert details.get("durable") is True, f"{name}: not durable"
        args = details.get("arguments", {})
        assert args.get("x-quorum-initial-group-size") == 3, f"{name}: wrong group size"
        bindings = api("GET", f"/bindings/{VHOST}/e/{quote(EXCHANGE,safe='')}/q/{encoded}")
        assert any(b.get("source") == EXCHANGE for b in bindings), f"{name}: binding absent"
        print(f"Partition {i}: {name} | quorum | durable | group size=3 | binding=OK")

    print("\nTopology declared. Next run these commands:")
    print("  docker compose exec rmq1 rabbitmqctl list_queues name type state")
    for name in QUEUES:
        print(f"  docker compose exec rmq1 rabbitmq-queues quorum_status --vhost / {name}")
    print("Do NOT treat declared group size as proof of live 3-replica membership.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, AssertionError) as exc:
        print(f"SETUP FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
