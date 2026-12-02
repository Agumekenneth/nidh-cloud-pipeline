#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

ENV_FILE="evidence/raw/m3-runtime/rbac-demo.env"
LOG_FILE="evidence/raw/m3-runtime/rbac-api.log"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: Saved RBAC credentials not found."
  exit 1
fi

if curl -fsS --max-time 3 \
  http://127.0.0.1:8001/dashboard >/dev/null 2>&1; then
  echo "RBAC dashboard is already running."
  echo "Open: http://127.0.0.1:8001/dashboard"
  exit 0
fi

if lsof -nP -iTCP:8001 -sTCP:LISTEN | grep -q LISTEN; then
  echo "ERROR: Port 8001 is occupied by another process."
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

export PYTHONPATH="$PWD/prototype"

nohup prototype/.venv/bin/python \
  -m uvicorn ingestion.app:app \
  --host 127.0.0.1 \
  --port 8001 \
  >> "$LOG_FILE" 2>&1 </dev/null &

for i in {1..15}; do
  if curl -fsS --max-time 2 \
    http://127.0.0.1:8001/dashboard >/dev/null 2>&1; then
    echo "RBAC dashboard started successfully."
    echo "Open: http://127.0.0.1:8001/dashboard"
    exit 0
  fi
  sleep 1
done

echo "Dashboard did not start. Check $LOG_FILE"
exit 1
