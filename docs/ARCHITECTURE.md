# Architecture

## Shape

```
 ┌──────────────────────────────────────────────────────────────────────┐
 │ Browser (React + TypeScript + Tailwind, built by Vite)               │
 │  sidebar · workspace · collapsible context panel · command palette   │
 └───────────────────────────────┬──────────────────────────────────────┘
                                 │ HTTP (same origin, 127.0.0.1)
 ┌───────────────────────────────▼──────────────────────────────────────┐
 │ FastAPI (Python)                                                     │
 │  routers → services → SQLite                                        │
 │                                                                      │
 │  ┌──────────────┐   ┌────────────────┐   ┌────────────────────────┐ │
 │  │ Orchestrator │──▶│ Memory engine  │──▶│ SQLite + FTS5          │ │
 │  │ (services)   │   │ 6 layers,      │   │ 40 tables, WAL,        │ │
 │  │              │   │ hybrid ranking │   │ versioned migrations   │ │
 │  │              │   └────────────────┘   └────────────────────────┘ │
 │  │              │   ┌────────────────┐                              │
 │  │              │──▶│ Tool registry  │──▶ validated, logged calls  │
 │  │              │   │ 20 typed tools │                              │
 │  │              │   └────────────────┘                              │
 │  └──────┬───────┘                                                    │
 └─────────┼────────────────────────────────────────────────────────────┘
           │ HTTP to 127.0.0.1:11434 only
 ┌─────────▼──────────────────────────┐
 │ Ollama                             │
 │  qwen3.5:9b     → reasoning, chat   │
 │  embeddinggemma → 768-d vectors    │
 └────────────────────────────────────┘
```

## Request flow (teaching)

1. The UI posts a message with a hint level.
2. Python loads the project snapshot, lesson context, retrieved memories and library excerpts.
3. A mode-specific system prompt is assembled (nine modes, four hint levels).
4. The message and bounded history go to Qwen through Ollama.
5. If Qwen requests a tool, the registry validates arguments, executes it, logs it, and returns the result to the model (max 4 iterations by default).
6. The final answer is stored with metadata; mistakes or memories the model chose to save are already persisted by tools.
7. Ending a session asks Qwen for an honest summary, which becomes an episodic memory.

Python owns every date, score, scheduling update, validation and database write. Qwen owns language and reasoning.

## Key decisions

| Decision | Why |
|---|---|
| Raw `sqlite3` + repository functions instead of an ORM | Fewer moving parts, explicit SQL, easy to audit, no hidden N+1. Migrations are versioned SQL files applied with `PRAGMA user_version`. |
| Official `fsrs` package (FSRS-6) | A well-tested implementation of the scheduler; Python persists card state and review logs. |
| No external vector database | Embeddings are stored as float32 blobs in SQLite and ranked in Python. Project-scale data does not justify another service. |
| Hybrid retrieval (FTS5 + cosine + recency + importance) | Works fully offline with keyword search, improves when EmbeddingGemma is available. |
| Two-stage curriculum generation | A 9B model truncates long JSON. Modules are generated first, then compact lesson outlines; an honest deterministic scaffold fills any module the model fails to expand. |
| Non-streaming responses | Tool-call loops are more reliable when each model turn completes before continuing. The UI shows an explicit "thinking locally" state. |
| Same-origin static serving in production | One process, no CORS complexity, no second server to babysit. Vite proxies `/api` during development. |
| No Docker, Redis, queues or cloud anything | Requirements are local-first with a 16 GB machine. Background work is limited to Short-lived FastAPI background tasks (document ingestion). |

## Resource choices for a 16 GB M1 Pro

- One model server (Ollama), one chat model loaded at a time.
- Default context window 8192 tokens, adjustable 2048–32768.
- Retrieval caps: 6 memories, 5 library chunks, 400 embedded chunks per document.
- No parallel inference calls inside a request except where an agent tool explicitly invokes one.
- SQLite in WAL mode keeps reads fast without a separate service.

## Frontend

React 18, TypeScript, Vite, Tailwind CSS with CSS-variable theming, Lucide icons, React Router. No component library runtime is shipped: the design system (buttons, cards, modals, tabs, charts, markdown renderer) is local code, so there are no remote assets and no hidden dependencies.

The right context panel is collapsible and only loads project context. The command palette (⌘K) searches projects, lessons, notes, cards, documents, mistakes and memories through `/api/search`.

## Security posture

- Server binds `127.0.0.1` by default and there is no authentication layer; this is a single-user local app.
- The tool registry validates every argument with Pydantic and logs calls.
- Learner Python runs in a separate process with a temp cwd, isolated interpreter, rlimits, a wall-clock timeout and process-group kill. On macOS, `sandbox-exec` denies network when available. See [known limitations](KNOWN_LIMITATIONS.md).
- File uploads are extension-whitelisted, size-capped and stored under `data/uploads` with generated names.
- Backups are plain SQLite files; restoring verifies integrity and creates a safety backup first.
