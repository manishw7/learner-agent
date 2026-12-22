# Local setup

## Prerequisites

- macOS with Homebrew (tested on Apple Silicon) or Linux
- Python 3.12+ (`python3 --version`)
- Node.js 20+ and npm (only for building the UI)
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

## Browser tests

Playwright drives Google Chrome (`channel: 'chrome'`) against a disposable data directory and a deterministic Ollama-compatible stub, so no real model or personal database is involved.

```bash
cd frontend
npm run build          # the backend serves the built UI
npx playwright test
```

The web server is started automatically on `127.0.0.1:8010`, with the stub on `11500`. E2E data lives under `frontend/e2e/.tmp/` and is pruned between runs; the real `data/` directory is explicitly refused.

## Teaching-quality evaluation

```bash
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --offline       # deterministic cases only
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode fast     # live local model
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode deep --cases A1,B1,G1
```

See [EVALUATION.md](EVALUATION.md). Results go to `backend/evals/results/*.json`; pass `--report` for a Markdown summary. Deep mode uses hidden reasoning with an expanded output budget, so it is slower.

## Tests

```bash
../.venv/bin/pip install -r backend/requirements-dev.txt   # adds pytest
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
