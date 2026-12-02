#!/usr/bin/env bash
# Run from the root of the NIDH repository; does not restart Docker or alter existing APIs.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -x prototype/.venv/bin/python ]] || { echo 'Missing prototype/.venv/bin/python'; exit 1; }
[[ -r experiments/m2-rabbitmq/.env ]] || { echo 'Missing RabbitMQ local .env'; exit 1; }
set -a
source experiments/m2-rabbitmq/.env
set +a
export PYTHONPATH="$PWD/prototype"
echo 'NIDH local practical dashboard: http://127.0.0.1:8002'
echo 'Keep this terminal open. Press Ctrl+C to stop only the dashboard.'
exec prototype/.venv/bin/python -m uvicorn practical_dashboard:app --host 127.0.0.1 --port 8002
