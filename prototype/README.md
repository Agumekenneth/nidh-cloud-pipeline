# NIDH Practical Operations Dashboard

A **local-only**, interactive presentation dashboard for the existing NIDH distributed prototype. It does not replace the underlying API, workers or Docker services.

## Install in the existing repository

From the NIDH repository root:

```bash
mkdir -p prototype
cp /path/to/practical_dashboard.py prototype/practical_dashboard.py
cp /path/to/practical_dashboard.html prototype/practical_dashboard.html
cp /path/to/start_dashboard.sh prototype/start_dashboard.sh
```

If you downloaded `nidh_practical_dashboard.zip` into your Mac's Downloads folder, from your NIDH repository root you can use:

```bash
unzip -o ~/Downloads/nidh_practical_dashboard.zip -d prototype
bash prototype/start_m3.sh
bash prototype/start_dashboard.sh
```

The zip is constructed to contain the three files at its top level, plus this README. If `unzip` reports a different structure, check the extracted files before running the script.

Open **http://127.0.0.1:8002** in your browser. Keep the terminal running. Ctrl+C stops the dashboard only.

## What you can do

- **Overview:** Monitor FastAPI's local 60-second ACK throughput and latencies, queue depth, stored vaccinations, sensor readings and mock alerts.
- **Run practicals:** Click to execute the actual existing vaccination duplicate/idempotency smoke test, sensor/mocked-SMS smoke test, E1 dry-run plan, or an optional 10-second synthetic E1 rehearsal.
- **Pipeline & nodes:** Inspect RabbitMQ's four quorum queue depths and six Docker node statuses. No kill/restart buttons.
- **Database & records:** Display D001/D002/D003 vaccination totals by vaccine and global submission receipt outcomes.
- **Milestone 4 evidence:** Display clearly labelled historical E1, E3 and E6 results, not fresh test outputs.

## Safety and limitations

- Bind **only** to `127.0.0.1`; the app intentionally does **not** implement RBAC and must never be hosted publicly or used with real health information.
- Uses existing `prototype/monitoring/snapshot.py` and its local RabbitMQ credentials, which are read from the existing `.env` file and never returned by the dashboard.
- Dashboard is not a scored E1–E6 experiment runner. A 10-second rehearsal is only a rehearsal, and results are stored as new, local evidence under `evidence/raw`.
- The smoke-test actions create new **synthetic** records. The dashboard does not reset Docker containers, drop databases, delete data, or send real SMS messages.
- Database totals include previous synthetic tests. API metrics are local to the original API process and reset after restart.
- A successful RabbitMQ publisher ACK is not proof that CockroachDB has committed the record; the smoke-test scripts check DB persistence separately.
- If you have not started the underlying API/workers using `bash prototype/start_m3.sh`, the dashboard will correctly show missing metrics and experiment failures.
