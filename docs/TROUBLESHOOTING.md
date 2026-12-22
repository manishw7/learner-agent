# Troubleshooting

## The app does not start

```bash
cat data/logs/server.log
```

- **Port 8000 is busy** — another process is listening. Find it with `lsof -nP -iTCP:8000 -sTCP:LISTEN`. Stop that process or change the port in `start.sh`/`stop.sh` together.
- **Missing Python packages** — `./.venv/bin/pip install -r backend/requirements.txt` (runtime) or `-r backend/requirements-dev.txt` (tests).
- **Permission denied** on `data/` — the folder must be writable by your user.

## Ollama is offline

Symptoms: a top bar "Ollama offline" chip, 503 errors from AI features with a clear hint.

```bash
ollama serve          # in another terminal
curl http://127.0.0.1:11434/api/tags
```

The app never switches to a cloud model. Deterministic features (reviews, planning, analytics, text search, backups) keep working.

## A model is missing

Settings shows the exact command, for example:

```bash
ollama pull qwen3.5:9b
ollama pull embeddinggemma
```

Nothing is downloaded automatically, even when a model is missing.

## The model is slow or times out

- First generation after loading a 9B model is slow (model load). Later turns are faster.
- Lower the context window in Settings (8192 → 4096).
- Close other memory-heavy apps.
- Long outputs (roadmaps, lessons) can take minutes on an M1 Pro. The UI keeps a loading state; do not start a second heavy request.

## "The local model ran out of output space"

The model's JSON was truncated at the output limit. The curriculum generator already retries with a tighter brief. If it persists:

- Increase the context window a little in Settings.
- Ask for a smaller roadmap (extra instructions: "3 modules only").
- Retry; generation is stochastic.

## Embeddings unavailable

Documents still ingest with keyword search (`text_only`). Check:

```bash
ollama list | grep embeddinggemma
curl http://127.0.0.1:11434/api/tags
```

Settings has a "use embeddings" toggle. When disabled, hybrid search degrades to FTS5 only.

## An uploaded document has status "error"

Open the document list: the error message is shown under the entry. Common causes: scanned PDF with no extractable text, a corrupt file, or an unsupported variant of a format. Delete it and try a text-based export.

## A document stays "processing"

The background task is in-process. If the server was killed mid-ingest, the status can remain. Delete and re-upload, or restart the server (processing does not resume automatically).

## SQLite "database is locked"

The app uses WAL with a 15s busy timeout. A lock usually means another long write (large ingest) is running. Wait, then retry. Do not open the live database with a second writing tool.

## The page is blank

The frontend was not built:

```bash
cd frontend && npm run build
```

or just run `./start.sh` again. Check the browser console; the backend logs are in `data/logs/server.log`.

## Tests fail unexpectedly

```bash
cd backend && ../.venv/bin/python -m pytest -q
```

Tests isolate their own data directory. If a test imports the app before `conftest.py` sets the environment (for example, running a single test file from the wrong cwd), run pytest from `backend/`.

## I want to inspect or reset data

```bash
./stop.sh
sqlite3 data/learner.db ".tables"
sqlite3 data/learner.db "select id, name from projects;"
# after making a backup:
# rm data/learner.db*
./start.sh
```

## Restoring a backup failed

Verify it first: Settings → Verify, or

```bash
curl http://127.0.0.1:8000/api/settings/backups/<filename>/verify
```

A backup that fails `PRAGMA integrity_check` or lacks the `projects` table is refused. Pick an older backup. The pre-restore safety backup is in `data/backups/`.
