#!/usr/bin/env bash
# Start Learner Agent locally on 127.0.0.1.
# Usage: ./start.sh [--dev]
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"

# Optional local configuration. Copy .env.example to .env and edit it.
if [ -f "$ROOT/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$ROOT/.env"
  set +a
fi

DATA="${LEARNER_DATA_DIR:-$ROOT/data}"
PIDS="$DATA/pids"
mkdir -p "$DATA/logs" "$PIDS" "$DATA/backups"

DEV=0
[ "${1:-}" = "--dev" ] && DEV=1

say() { printf '%s\n' "$*"; }
require() {
  if ! command -v "$1" >/dev/null 2>&1; then
    say "Error: '$1' is required but was not found on PATH."
    exit 1
  fi
}
require python3
require curl

port_in_use() {
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1
  else
    nc -z 127.0.0.1 8000 >/dev/null 2>&1
  fi
}
port_owner() {
  command -v lsof >/dev/null 2>&1 && lsof -nP -iTCP:8000 -sTCP:LISTEN 2>/dev/null | tail -n +2
}

# ---- Python ---------------------------------------------------------------
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  say "Creating Python virtual environment (.venv)…"
  python3 -m venv "$ROOT/.venv"
fi
PY="$ROOT/.venv/bin/python"
MARKER="$ROOT/.venv/.requirements-installed"
if [ ! -f "$MARKER" ] || [ "$ROOT/backend/requirements.txt" -nt "$MARKER" ]; then
  say "Installing Python dependencies…"
  "$ROOT/.venv/bin/pip" install -q -r "$ROOT/backend/requirements.txt"
  touch "$MARKER"
fi

# ---- Frontend -------------------------------------------------------------
FRESH_MARKER="$ROOT/frontend/node_modules/.package-lock.json"
FRONTEND_MANIFEST="$ROOT/frontend/package-lock.json"
[ -f "$FRONTEND_MANIFEST" ] || FRONTEND_MANIFEST="$ROOT/frontend/package.json"
if [ ! -d "$ROOT/frontend/node_modules" ] || [ ! -f "$FRESH_MARKER" ] || [ "$FRONTEND_MANIFEST" -nt "$FRESH_MARKER" ]; then
  require npm
  say "Installing frontend dependencies (this needs internet once)…"
  (cd "$ROOT/frontend" && npm install --no-audit --no-fund)
fi

needs_build=0
if [ ! -f "$ROOT/frontend/dist/index.html" ]; then
  needs_build=1
elif find "$ROOT/frontend/src" "$ROOT/frontend/index.html" "$ROOT/frontend/package.json" \
  "$ROOT/frontend/tailwind.config.js" "$ROOT/frontend/vite.config.ts" "$ROOT/frontend/postcss.config.js" \
  -newer "$ROOT/frontend/dist/index.html" 2>/dev/null | grep -q .; then
  needs_build=1
fi
if [ "$needs_build" = "1" ]; then
  require npm
  say "Building the frontend…"
  (cd "$ROOT/frontend" && npm run build)
fi

# ---- Ollama ---------------------------------------------------------------
OLLAMA_URL="${LEARNER_OLLAMA_URL:-http://127.0.0.1:11434}"
if ! command -v ollama >/dev/null 2>&1; then
  say "Warning: 'ollama' is not on PATH. Install Ollama to use AI features."
elif ! curl -sf --max-time 2 "$OLLAMA_URL/api/tags" >/dev/null 2>&1; then
  say "Warning: Ollama is not running at $OLLAMA_URL."
  say "         Start it in another terminal with:  ollama serve"
  say "         The app still starts; deterministic features work without the model."
else
  say "Ollama is reachable at $OLLAMA_URL."
  if ! curl -s "$OLLAMA_URL/api/tags" | grep -q '"qwen3.5'; then
    say "Warning: the default chat model qwen3.5:9b is not installed."
    say "         Install it yourself with:  ollama pull qwen3.5:9b"
  fi
fi

# ---- Backend --------------------------------------------------------------
if [ -f "$PIDS/backend.pid" ] && kill -0 "$(cat "$PIDS/backend.pid")" 2>/dev/null; then
  say "Learner Agent is already running (pid $(cat "$PIDS/backend.pid"))."
else
  rm -f "$PIDS/backend.pid"
  if port_in_use; then
    say "Error: port 8000 is already in use by another process:"
    port_owner || true
    say ""
    say "Learner Agent was NOT started. Stop that process (or change the port in both scripts) and retry."
    exit 1
  fi
  say "Starting the local server…"
  nohup "$PY" -m uvicorn app.main:app --app-dir "$ROOT/backend" --host 127.0.0.1 --port 8000 \
    > "$DATA/logs/server.log" 2>&1 &
  echo $! > "$PIDS/backend.pid"
fi

READY=0
for _ in $(seq 1 40); do
  if curl -sf --max-time 1 "http://127.0.0.1:8000/api/health" >/dev/null 2>&1; then READY=1; break; fi
  sleep 0.5
done
if [ "$READY" != "1" ]; then
  say "The server did not become healthy. Last log lines:"
  tail -n 25 "$DATA/logs/server.log" || true
  exit 1
fi

# ---- Optional Vite dev server ---------------------------------------------
if [ "$DEV" = "1" ]; then
  if [ -f "$PIDS/vite.pid" ] && kill -0 "$(cat "$PIDS/vite.pid")" 2>/dev/null; then
    say "Vite dev server already running (pid $(cat "$PIDS/vite.pid"))."
  else
    (cd "$ROOT/frontend" && nohup ./node_modules/.bin/vite --host 127.0.0.1 --port 5173 \
      > "$DATA/logs/vite.log" 2>&1 & echo $! > "$PIDS/vite.pid")
  fi
fi

say ""
say "Learner Agent is running."
say "  App:      http://127.0.0.1:8000"
say "  API docs: http://127.0.0.1:8000/api/docs"
[ "$DEV" = "1" ] && say "  Dev UI:   http://127.0.0.1:5173 (Vite, hot reload)"
say "  Data:     $DATA"
say "  Stop:     ./stop.sh"
