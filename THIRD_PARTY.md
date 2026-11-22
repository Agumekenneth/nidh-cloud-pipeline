# THIRD_PARTY — software provenance and licence register (DSC3219 NIDH)

**Updated:** 2026-11-22  
**Scope:** Code and infrastructure declared in the repository's Milestone 3 prototype, plus the separate M2 CouchDB comparison. This is **not yet a complete machine-resolved software bill of materials (SBOM)**: see verification actions below.

**Provenance method:** Versions below were read from version-controlled `prototype/requirements.txt` and Docker Compose files. Licence names and notices were checked against upstream project/package records; the actual `prototype/.venv` installed transitive versions, pinned container **image digests**, and installed Docker Desktop build still need machine-level capture by the student. This register does not assert licences are owned, that an enterprise licence key exists, or that all bundled container-image libraries share the top-level licence.

## Runtime and test framework dependencies

| Component | Declared version / tag | Licence or terms (upstream) | Source / licence reference | Use in this project |
|---|---|---|---|---|
| RabbitMQ Server + management plugin | `rabbitmq:4.3.8-management` | Mozilla Public License **2.0 (MPL-2.0)** for RabbitMQ server/core plugins | [RabbitMQ server licence](https://github.com/rabbitmq/rabbitmq-server/blob/main/LICENSE) | Three-node local messaging cluster; M3 three logical vaccination quorum partitions and one separate sensor quorum queue; management API/diagnostics |
| CockroachDB | `cockroachdb/cockroach:v26.2.12` | **CockroachDB Software License (CSL)** — **source-available, not MIT, Apache-2.0 or BSL 1.1 for this version**; runtime licence status must be checked | [CockroachDB licensing FAQ for v26.2](https://www.cockroachlabs.com/docs/v26.2/licensing-faqs), [source licence](https://github.com/cockroachdb/cockroach/blob/master/LICENSE) | Three-node SQL persistence, UUID receipts, canonical vaccinations, sensor and mock-alert tables, read audit |
| FastAPI | `0.115.12` | MIT | [PyPI release](https://pypi.org/project/fastapi/0.115.12/), [licence](https://github.com/fastapi/fastapi/blob/master/LICENSE) | HTTP ingestion/read API, dashboard endpoint, monitoring |
| Uvicorn | `0.34.2` | BSD-3-Clause | [PyPI release](https://pypi.org/project/uvicorn/0.34.2/) | Local ASGI server for FastAPI |
| Pydantic | `2.11.4` | MIT | [PyPI release](https://pypi.org/project/pydantic/2.11.4/) | Synthetic record schema validation, UUIDv4, type and timestamp constraints |
| Pika | `1.5.0` | BSD-3-Clause | [PyPI release](https://pypi.org/project/pika/1.5.0/), [source/licence](https://github.com/pika/pika) | RabbitMQ AMQP producer confirms, vaccine and sensor consumers |
| HTTPX | `0.28.1` | BSD-3-Clause | [PyPI release](https://pypi.org/project/httpx/0.28.1/), [source](https://github.com/encode/httpx) | Controlled submission scripts and FastAPI testing |
| pytest | `8.3.5` | MIT | [PyPI release](https://pypi.org/project/pytest/8.3.5/), [project licence](https://docs.pytest.org/en/stable/license.html) | Offline unit tests; 57 tests passed on student's Mac on 2026-11-22 |
| Psycopg 3 and binary extra | `psycopg[binary]==3.2.12` | LGPL-3.0-only (Psycopg 3 packages) | [PyPI release](https://pypi.org/project/psycopg/3.2.12/), [source/licence](https://github.com/psycopg/psycopg), [binary distribution](https://pypi.org/project/psycopg-binary/3.2.12/) | Postgres-wire client for CockroachDB transactions, reads, reconciliation, monitoring |
| Python interpreter / standard library | Host Python `3.12.x` (patch not captured here) | Python Software Foundation License (PSF); third-party modules may differ | [Python licence](https://docs.python.org/3/license.html) | Host runtime, synthetic generator, HTTP API, background workers |
| Docker Compose CLI | Student's earlier reported `v2.31.0-desktop.2` (verify live) | Apache-2.0 for Docker Compose open-source code | [Compose source/licence](https://github.com/docker/compose/blob/main/LICENSE) | Starting existing RabbitMQ and CockroachDB Compose projects; independently stoppable local containers |
| Docker Desktop | Version **not recorded** here; student used macOS Docker Desktop | **Docker Subscription Service Agreement**, not the same terms as the open-source Compose CLI | [Docker Desktop licensing](https://docs.docker.com/subscription-billing/desktop-license/) | Mac container/virtualization runtime; check applicable educational/personal-use terms |

## Historical M2 comparison — not M3 runtime

| Component | Declared tag | Licence | Source | Scope |
|---|---|---|---|---|
| Apache CouchDB | `couchdb:3.5.3` | Apache-2.0 for the Apache CouchDB project (container image includes other software with separate licences) | [Apache CouchDB](https://couchdb.apache.org/), [upstream licence file](https://github.com/apache/couchdb/blob/main/LICENSE) | `experiments/m2-couchdb/compose.yaml`; independent M2 feasibility comparison. **Excluded** from `prototype/start_m3.sh` |

## CockroachDB licensing caution — important for the exam timeline

The repo uses **v26.2.12**, which belongs to the **CockroachDB Software License (CSL)** line (v24.3+). Per [CockroachDB's v26.2 FAQ](https://www.cockroachlabs.com/docs/v26.2/licensing-faqs):

- A **multi-node** self-hosted cluster with **no licence key** receives a **seven-day grace period** after initialization; thereafter the database may be **throttled**. This may distort future Milestone 4 throughput/latency experiments.
- The vendor specifically says non-commercial academic research should **obtain an Enterprise Free licence**. Eligibility, telemetry requirements, expiry, and any actual licence installed in this student cluster are **not verified**.
- **Do not publish a licence key or paste its contents into chat, screenshots, Git or logs.** The student should inspect its status privately using the official docs/console before load tests.
- No claim is made that this local exam cluster has a purchased or free Enterprise licence or that its current 3-node operation is proof of entitlement.

This version's **CSL must not be misidentified as the older BSL**. Source availability does not equal OSI-certified open-source licensing.

## Provenance, attribution and usage conditions

1. Third-party tools and container images were **used as off-the-shelf dependencies**, not copied into the NIDH repo. Original student project files are recorded separately in Git. Retain copyright and attribution notices from components redistributed with any demonstration or archive; do not remove upstream licences from packaged binaries.
2. No external application template or code snippet from an unrelated GitHub project is claimed as copied into M3. If the student used such material, add the exact original repository, commit/URL, licence, files and modifications before final submission.
3. This file is **not** a complete list of transitively installed Python packages or bundled Linux/Erlang/OTP/C libraries; those require their individual notices if redistributed. Docker image tags may move; capture the specific `RepoDigests` and the locally installed package versions before freezing the prototype.
4. Local `--insecure` CockroachDB and password-backed plaintext AMQP connections are for **fully synthetic localhost** experiments only. No real health data, SMS transmission or production deployment is authorized.
5. The assistant helped design and draft M3 code, tests and documentation. That assistance should be declared in **each affected milestone's AI-use statement** and the individual contribution log; do not misrepresent AI output as a journal/reference authority.


## Student-observed Python environment snapshot (2026-11-22)

The student ran `source prototype/.venv/bin/activate` followed by `python -m pip list --format=freeze` in the NIDH project directory. The output below is **the full 23-distribution installed inventory reported by that command**, not a claim that each licence was individually audited. **All seven declared top-level dependencies in `prototype/requirements.txt` match the observed installed versions.** The `psycopg[binary]` extra also installed `psycopg-binary==3.2.12`. The other entries are indirect dependencies or packaging tooling. Some transitive versions are not pinned in the direct requirements; installing on a different date or platform may resolve differently.

| Installed distribution | Observed version | Provenance category |
|---|---|---|
| annotated-types | 0.8.0 | Indirect |
| anyio | 4.16.0 | Indirect |
| certifi | 2026.11.20 | Indirect |
| click | 8.5.1 | Indirect |
| fastapi | 0.115.12 | Direct requirement |
| h11 | 0.16.0 | Indirect |
| httpcore | 1.0.9 | Indirect |
| httpx | 0.28.1 | Direct requirement |
| idna | 3.20 | Indirect |
| iniconfig | 2.3.1 | Indirect |
| packaging | 26.3 | Indirect |
| pika | 1.5.0 | Direct requirement |
| pip | 24.2 | Packaging tooling |
| pluggy | 1.7.0 | Indirect |
| psycopg | 3.2.12 | Direct requirement |
| psycopg-binary | 3.2.12 | Resolved from required `psycopg[binary]` extra |
| pydantic | 2.11.4 | Direct requirement |
| pydantic_core | 2.33.2 | Indirect |
| pytest | 8.3.5 | Direct requirement |
| starlette | 0.46.2 | Indirect |
| typing_extensions | 4.16.0 | Indirect |
| typing-inspection | 0.4.5 | Indirect |
| uvicorn | 0.34.2 | Direct requirement |

**Remaining evidence and legal checks:** run `python -m pip check` to check installed dependency constraints; capture the actual local Docker image digests for `rabbitmq:4.3.8-management` and `cockroachdb/cockroach:v26.2.12`; capture the installed Docker Compose version; inspect individual transitive-package licence metadata and redistributed notices before claiming the full SBOM/licence audit is complete. Do not treat `pip list` as `pip check`, and do not publish database licence strings or credentials.

## Local verification actions still required

Run from the project root in the student's Mac terminal (these commands are read-only and must not print tokens or licence keys):

```bash
source prototype/.venv/bin/activate
python -m pip list --format=freeze
docker compose version
docker image inspect rabbitmq:4.3.8-management cockroachdb/cockroach:v26.2.12 --format '{{.RepoTags}} {{.RepoDigests}}'
```

Optionally verify `docker version` and Docker Desktop's About screen to record installed versions. **Do not share registry credentials, environment variables, database licence strings or private values.** Review the installed package list against the direct requirements and add third-party/transitive licence references or generate a formal SBOM before final submission.

The other M3 submission files still needing student verification include the actual contributions log, AI-use declaration, recorded <=5-minute demonstration, and final `m3-prototype` tag.

## Verified local environment follow-up (student terminal, 2026-11-22)

The student subsequently executed `python -m pip check`, which returned **"No broken requirements found."** This validates installed dependency constraints, but does not independently audit package licences or create a full SBOM.

The student also recorded these read-only Docker results:

| Component | Local observation |
|---|---|
| Docker Compose CLI | `v2.31.0-desktop.2` |
| RabbitMQ image tag | `rabbitmq:4.3.8-management` |
| RabbitMQ repository digest | `rabbitmq@sha256:d1150154e5bb43773513548d2b1f541bb6d63bb49377baf2e21de303c2c62bb3` |
| CockroachDB image tag | `cockroachdb/cockroach:v26.2.12` |
| CockroachDB repository digest | `cockroachdb/cockroach@sha256:4f6ce1f246b7026d0040506ba51250393558c29f7b9812907e3ca811117d2fb2` |

These digests identify the observed image artifacts. They are not evidence that a particular CockroachDB enterprise licence is installed or that redistributable-image component licences have been fully audited. **Pending:** independently check CockroachDB licence status privately before Milestone 4 load tests, plus transitive licence notices where redistribution applies. Do not commit licence keys or secrets.
