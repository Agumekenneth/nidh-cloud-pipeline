# M2 — Three-node Apache CouchDB startup feasibility pilot

**Status: Initial three-container startup observed in student terminal output on 21 Nov 2026. Actual CouchDB memory usage, API readiness, cluster formation and replication remain unverified.** This Docker Compose project starts three separate CouchDB 3.5.3 containers with independent data volumes, fixed per-container RAM ceilings (768 MiB each), the same Erlang cookie and HTTP authentication settings. **Starting containers does not form a distributed cluster.** Join the nodes only after verifying startup and memory headroom; do not yet claim replication or exam compliance.

The pilot is **isolated**: Compose project name `nidh-m2-couchdb`, and CouchDB is only exposed at `http://127.0.0.1:15984` on the host. It does not connect to, modify, or delete the existing Loyce PostgreSQL, RabbitMQ or Floci containers.

## Initial pilot — do only this first

From the repository root:

```bash
git switch agume
git pull --ff-only origin agume
cd experiments/m2-couchdb
```

Generate local random secrets without overwriting any existing `.env`. Do not display the generated secrets:

```bash
python3 - <<'PY'
from pathlib import Path
import secrets
p = Path(".env")
if p.exists():
    print("Existing .env preserved")
else:
    p.write_text(
        "NIDH_COUCH_USER=nidh_lab\n"
        + "NIDH_COUCH_PASSWORD=" + secrets.token_urlsafe(24) + "\n"
        + "NIDH_COUCH_SECRET=" + secrets.token_hex(32) + "\n"
        + "NIDH_COUCH_COOKIE=" + secrets.token_hex(32) + "\n"
    )
    print("Created local CouchDB credentials in .env")
PY
```

**Important:** The Python script must produce four separate lines in `.env`; do not display or commit secrets.

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker stats --no-stream
```

Inspect the health of the host-bound coordinator, without exposing credentials:

```bash
python3 - <<'PY'
from pathlib import Path
import base64, json, urllib.request
v = dict(line.strip().split("=",1) for line in Path(".env").read_text().splitlines() if "=" in line)
auth = base64.b64encode((v["NIDH_COUCH_USER"]+":"+v["NIDH_COUCH_PASSWORD"]).encode()).decode()
r=urllib.request.Request("http://127.0.0.1:15984/",headers={"Authorization":"Basic "+auth})
with urllib.request.urlopen(r,timeout=10) as reply:
    obj=json.load(reply)
print("CouchDB response version:",obj.get("version"))
PY
```

Stop at this gate and review the output before enabling the cluster. Three running single-node containers are **not** evidence of clustered replication or majority availability. Save the actual CPU/RAM measurements alongside existing RabbitMQ measurements. If Docker memory pressure is high, stop only this project via `docker compose stop` and report it.

## Next test after startup passes

Use CouchDB's official `/_cluster_setup` endpoint to call `enable_cluster` on each node, `add_node` for couch2 and couch3, then `finish_cluster`. Verify `/_membership` has matching `all_nodes` and `cluster_nodes` with all three names. After forming the cluster, create a **synthetic-only** test DB with verified `n=3` and `q=2` shard placement, run read/write quorum checks and separately investigate the two-document receipt/canonical-dose crash window. Do not assume CouchDB supports arbitrary multi-document ACID transactions.

Do **not** run `docker compose down --volumes`, `docker volume prune`, or `docker system prune`.

## Primary references

- [Apache CouchDB official Docker image documentation](https://github.com/apache/couchdb-docker/blob/main/README.md) — `NODENAME` and `COUCHDB_ERLANG_COOKIE`
- [Apache CouchDB cluster setup](https://docs.couchdb.org/en/stable/setup/cluster.html)
- [Apache CouchDB cluster configuration](https://docs.couchdb.org/en/stable/config/cluster.html)
- [Docker Official CouchDB 3.5.3 image](https://hub.docker.com/_/couchdb)
