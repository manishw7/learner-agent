#!/usr/bin/env bash
# Start Learner Agent locally on 127.0.0.1.
# Usage: ./start.sh [--dev]
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
DATA="$ROOT/data"
PIDS="$DATA/pids"
mkdir -p "$DATA/logs" "$PIDS" "$DATA/backups"

DEV=0
[ "${1:-}" = "--dev" ] && DEV=1

say() { printf '%s\n' "$*"; }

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
if [ ! -d "$ROOT/frontend/node_modules" ]; then
  say "Installing frontend dependencies (this needs internet once)…"
  (cd "$ROOT/frontend" && npm install --no-audit --no-fund)
fi

needs_build=0
if [ ! -f "$ROOT/frontend/dist/index.html" ]; then
  needs_build=1
elif find "$ROOT/frontend/src" "$ROOT/frontend/index.html" "$ROOT/frontend/package.json" -newer "$ROOT/frontend/dist/index.html" 2>/dev/null | grep -q .; then
  needs_build=1
fi
if [ "$needs_build" = "1" ]; then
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
