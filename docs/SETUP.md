# Local setup

## Prerequisites

- macOS with Homebrew (tested on Apple Silicon) or Linux
- Python 3.11+ (`python3 --version`)
- Node.js 18+ and npm (only for building the UI)
- Ollama installed and running

## Install and run

```bash
cd /Users/manishwagle/Desktop/Leaner-Agent
./start.sh
```

`start.sh` creates `.venv`, installs backend requirements, installs frontend packages if `node_modules` is missing, builds `frontend/dist` when sources are newer, checks Ollama, starts uvicorn on `127.0.0.1:8000` and waits for the health endpoint.

Open http://127.0.0.1:8000. Stop with `./stop.sh`.

## Models

The app checks what is installed and never downloads anything itself.

```bash
ollama pull qwen3.5:9b
ollama pull embeddinggemma
```

If a model is missing, Settings shows the exact `ollama pull` command and the affected features are disabled with a clear error.

## Development

```bash
./start.sh --dev
# UI with hot reload: http://127.0.0.1:5173
# API + docs:        http://127.0.0.1:8000/api/docs
```

Or manually:

```bash
cd backend && ../.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
cd frontend && npm run dev
```

## Tests

```bash
cd backend && ../.venv/bin/python -m pytest -q
```

Tests use a throwaway data directory and an unreachable Ollama URL, so they never touch your real database or models.

Live model check (slow, requires Qwen):

```bash
LEARNER_DATA_DIR=/tmp/learner-live PYTHONPATH=backend ./.venv/bin/python backend/tests/live_llm_check.py
```

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `LEARNER_DATA_DIR` | `<project>/data` | Where the database, uploads and backups live |
| `LEARNER_OLLAMA_URL` | `http://127.0.0.1:11434` | Local Ollama endpoint (no cloud fallback exists) |
| `LEARNER_CHAT_MODEL` | `qwen3.5:9b` | Default chat model when the setting is absent |
| `LEARNER_EMBED_MODEL` | `embeddinggemma:latest` | Default embedding model |
| `LEARNER_CONTEXT_WINDOW` | `8192` | Default context |

Model, context, temperature and retrieval settings can also be changed in the app under Settings.

## Resetting

There is no reset button by design. To start over, **back up first**, then remove the database while the app is stopped:

```bash
./stop.sh
cp data/learner.db data/backups/manual-before-reset.db
rm data/learner.db data/learner.db-wal data/learner.db-shm
./start.sh
```

Uploaded documents live in `data/uploads`; delete them deliberately if you want them gone too.
