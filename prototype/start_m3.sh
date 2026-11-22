#!/usr/bin/env bash
# Warm-start an already-provisioned LOCAL, synthetic-only NIDH M3 prototype.
# Never recreates/removes containers or volumes; never initializes CockroachDB.
# Usage: bash prototype/start_m3.sh [start|status]
set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ACTION="${1:-start}"
case "$ACTION" in start|status) ;; *)
  echo "Usage: bash prototype/start_m3.sh [start|status]" >&2
  exit 2 ;;
esac
RMQ_FILE="$ROOT/experiments/m2-rabbitmq/compose.yaml"
DB_FILE="$ROOT/experiments/m2-cockroachdb/compose.yaml"
ENV_FILE="$ROOT/experiments/m2-rabbitmq/.env"
PY="$ROOT/prototype/.venv/bin/python"
LOGS="$ROOT/evidence/raw/m3-runtime"
fail() { echo "FAIL: $*" >&2; exit 1; }
info() { echo "INFO: $*"; }

for binary in docker curl lsof pgrep; do
  command -v "$binary" >/dev/null 2>&1 || fail "Missing $binary"
done
[[ -x "$PY" ]] || fail "Install prototype/.venv and pinned requirements first."
[[ -r "$ENV_FILE" ]] || fail "Missing trusted local RabbitMQ .env."
# Source only the trusted local file previously created by the student.
set -a
source "$ENV_FILE"
set +a
[[ -n "${NIDH_RMQ_USER:-}" && -n "${NIDH_RMQ_PASSWORD:-}" ]] \
  || fail "Missing RabbitMQ username/password in local env."

if [[ "$ACTION" == start ]]; then
  info "Starting EXISTING NIDH infrastructure without recreation or volume changes."
  docker compose -f "$DB_FILE" start || fail "Could not start existing CockroachDB."
  docker compose -f "$RMQ_FILE" start || fail "Could not start existing RabbitMQ."
fi

running() {
  [[ "$(docker inspect -f '{{.State.Running}}' "$1" 2>/dev/null || true)" == true ]]
}
healthy() {
  [[ "$(docker inspect -f '{{.State.Health.Status}}' "$1" 2>/dev/null || true)" == healthy ]]
}
all_nodes_ok() {
  local n
  for n in 1 2 3; do
    running "nidh-m2-cockroachdb-roach$n-1" || return 1
    running "nidh-m2-rabbitmq-rmq$n-1" || return 1
    healthy "nidh-m2-rabbitmq-rmq$n-1" || return 1
  done
}
if [[ "$ACTION" == start ]]; then
  ready=0
  for ((i=1; i<=45; i++)); do
    if all_nodes_ok; then ready=1; break; fi
    sleep 2
  done
  [[ "$ready" == 1 ]] || fail "Infra not fully healthy; check Docker memory and compose ps -a."
else
  all_nodes_ok || fail "NIDH containers missing, stopped or unhealthy."
fi
info "PASS: 3 RabbitMQ nodes healthy and 3 CockroachDB nodes running."

export PYTHONPATH="$ROOT/prototype"
# Verify the existing schema without modifying any rows.
"$PY" - <<'PY'
import os
import psycopg
url = os.getenv("NIDH_DB_URL", "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable")
try:
    with psycopg.connect(url, connect_timeout=8) as conn:
        with conn.cursor() as c:
            for name in ("vaccinations", "submission_receipts", "sensor_readings", "mock_sms_alerts", "read_audit"):
                c.execute("SELECT 1 FROM nidh_m3.public." + name + " LIMIT 1")
except psycopg.Error:
    raise SystemExit("FAIL: Existing nidh_m3 SQL tables unavailable; do not rerun cockroach init.")
print("PASS: Existing nidh_m3 schema reachable.")
PY

# Require all 3 M3 Raft voters and an elected leader for each queue.
for queue in nidh.m3.vaccination.p0 nidh.m3.vaccination.p1 \
             nidh.m3.vaccination.p2 nidh.m3.sensor.readings; do
  details="$(docker compose -f "$RMQ_FILE" exec -T rmq1 \
    rabbitmq-queues quorum_status --vhost / "$queue" 2>/dev/null)" \
    || fail "Could not inspect M3 quorum queue $queue."
  voters="$(printf '%s\n' "$details" | grep -c 'voter' || true)"
  leaders="$(printf '%s\n' "$details" | grep -c 'leader' || true)"
  [[ "$voters" == 3 && "$leaders" == 1 ]] \
    || fail "$queue lacks 3 voters and an elected leader."
  info "PASS: $queue has three voting members and one leader."
done

if [[ "$ACTION" == status ]]; then
  if curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8000/health >/dev/null &&
     curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8000/metrics/detailed >/dev/null; then
    info "PASS: updated M3 FastAPI responds on localhost:8000."
  else
    info "FastAPI monitoring route not accessible; status command does not start it."
  fi
  info "Read-only status completed; no processes or containers were changed."
  exit 0
fi

mkdir -p "$LOGS"
# An existing manual Uvicorn must not be killed, replaced or duplicated.
if lsof -nP -iTCP:8000 -sTCP:LISTEN | grep -q 'LISTEN'; then
  curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8000/health >/dev/null \
    || fail "Port 8000 already in use but API health is not reachable."
  curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8000/metrics/detailed >/dev/null \
    || fail "Port 8000 occupied by a service without the detailed monitoring route."
  info "Reusing existing FastAPI on localhost:8000."
else
  nohup "$PY" -m uvicorn ingestion.app:app --host 127.0.0.1 --port 8000 \
    >>"$LOGS/api.log" 2>&1 </dev/null &
  api_pid=$!
  echo "$api_pid" > "$LOGS/api.pid"
  api_ready=0
  for ((i=1; i<=20; i++)); do
    if curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8000/metrics/detailed \
       >/dev/null 2>&1; then
      api_ready=1
      break
    fi
    kill -0 "$api_pid" 2>/dev/null || break
    sleep 1
  done
  [[ "$api_ready" == 1 ]] || fail "FastAPI failed to start; inspect $LOGS/api.log."
  info "Started FastAPI (PID $api_pid)."
fi

start_worker_if_missing() {
  local module="$1" label="$2" pidfile="$LOGS/$2.pid" logfile="$LOGS/$2.log" pid=""
  if [[ -s "$pidfile" ]]; then
    pid="$(cat "$pidfile")"
    if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null &&
       ps -p "$pid" -o command= | grep -q -- " -m $module"; then
      info "Reusing previously managed $label worker (PID $pid)."
      return
    fi
  fi
  # Avoid duplicates of workers that the student started in another terminal.
  if pgrep -f " -m ${module//./[.]}([[:space:]]|$)" >/dev/null 2>&1; then
    info "Reusing manually started $label worker."
    return
  fi
  nohup "$PY" -m "$module" >>"$logfile" 2>&1 </dev/null &
  pid=$!
  echo "$pid" > "$pidfile"
  sleep 1
  kill -0 "$pid" 2>/dev/null || fail "$label worker exited; inspect $logfile."
  info "Started $label worker (PID $pid); log: $logfile."
}
start_worker_if_missing worker.processor vaccination
start_worker_if_missing sensors.worker sensor

info "PASS: M3 warm startup complete; all persistent Docker volumes preserved."
info "Dashboard: http://127.0.0.1:8000/dashboard"
info "Metrics: http://127.0.0.1:8000/metrics/detailed"
info "Background logs: $LOGS"
info "NOTE: role-based reads require valid NIDH_ANALYST_TOKEN, NIDH_OFFICER_TOKEN, NIDH_OFFICER_DISTRICT in API environment."
info "LIMIT: this is a previously provisioned warm start, not a fresh installation or fault/durability test."
