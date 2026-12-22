#!/usr/bin/env bash
# Stop only the processes started by this project's start.sh.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
if [ -f "$ROOT/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$ROOT/.env"
  set +a
fi
PIDS="${LEARNER_DATA_DIR:-$ROOT/data}/pids"

stop_one() {
  local file="$1" label="$2" pattern="$3"
  [ -f "$file" ] || return 0
  local pid
  pid="$(cat "$file" 2>/dev/null || true)"
  if [ -z "${pid:-}" ] || ! kill -0 "$pid" 2>/dev/null; then
    rm -f "$file"
    echo "$label is not running."
    return 0
  fi
  # Safety: never kill an unrelated process that reused the PID.
  if ! ps -p "$pid" -o command= 2>/dev/null | grep -q "$pattern"; then
    rm -f "$file"
    echo "$label: pid $pid does not look like this app; not killing it."
    return 0
  fi
  kill "$pid" 2>/dev/null || true
  for _ in $(seq 1 20); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.25
  done
  if kill -0 "$pid" 2>/dev/null; then
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$file"
  echo "$label stopped (pid $pid)."
}

stop_one "$PIDS/vite.pid" "Vite dev server" "vite"
stop_one "$PIDS/backend.pid" "Learner Agent server" "uvicorn"

# Ollama is a shared service and is intentionally left running.
echo "Done. Ollama (if running) was left untouched."
