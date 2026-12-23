# Learner Agent

A local-first personal AI learning OS: adaptive curricula, Socratic teaching, mastery paths, spaced repetition, grounded reading, IELTS preparation and honest analytics - running entirely on your own machine.

Learner Agent is not a chatbot wrapper. It keeps a persistent learner model (projects, memories, mistakes, mastery evidence and review history), teaches through structured modes, verifies what Python can verify exactly, and helps you become independent of the AI.

## Overview

- **Private by construction.** Inference goes to a local [Ollama](https://ollama.com) server; data lives in one SQLite database inside the project folder. No account, cloud model, telemetry or remote assets.
- **One learner, many subjects.** Every project (German, IELTS, GRE, deep learning, programming, research reading…) has isolated curricula, memories, mistakes and review queues.
- **Evidence over vibes.** Diagnostic outcomes are classified in Python, mastery is capped until there is enough evidence, and AI-estimated mastery is displayed separately from independently verified assessment.
- **Built for a 16 GB Apple-silicon laptop.** One model server, modest context windows, incremental document indexing and batched work.

## Key features

**Learning structure**
- Multiple independent projects with objectives, deadlines and weekly time budgets.
- Cold-start diagnostics that preserve your original answers and confidence.
- Diagnostic-driven, editable curriculum generation with lessons written on demand.
- **Mastery Paths**: editable prerequisite graphs of knowledge points with evidence-based status.
- **Interactive books** generated section-by-section from your own documents, with page-level citations.
- Fast/Deep reasoning modes, switchable globally or per teaching message.

**Teaching and practice**
- Socratic teaching room with nine behavioural modes, four progressive hint levels, streaming, cancellation and tool activity.
- Practice engine: quizzes, exact-checked math, sandboxed coding, language dialogues, IELTS/GRE tasks, case studies, interviews, teach-back.
- Simulations that withhold outcomes until you commit to a decision, prediction, risks and missing information.
- Solve (Python-verified), Local Research (cited over your library) and Visualize (safe diagrams, never generated HTML/JS).

**Memory and retention**
- Six memory layers with hybrid FTS5 + embedding retrieval and an inspectable evidence trail.
- FSRS-6 spaced repetition (Python owns every review date), flashcards, review centre and TSV/JSON export.
- Mistake journal with corrections, retests and recurring-pattern analysis.
- Question Bank for complex questions, separate from flashcards.

**Knowledge**
- Local library for PDF, DOCX, PPTX, Markdown, TXT, CSV, HTML, code and audio, with page/section references.
- Immersive split-screen reading, highlights and a selection-aware Little Tutor.
- Skills and personas as approved local Markdown.

**IELTS Academic**
- A dedicated workspace with a nine-branch mastery path, criterion-based writing feedback, text-based speaking practice (pronunciation explicitly not assessed), reading/listening generation, revision cards, a weekly plan and a timed mock structure.
- Bands are AI-estimated practice feedback - never an official IELTS score.

**Insights**
- Analytics that separate self-reported confidence, observed accuracy, AI-estimated mastery and verified assessment.
- Deterministic daily planner with reasons for every recommended activity.
- XP, levels, streaks and achievements for real learning events, not chat volume.

**Trust**
- Complete backups (database + uploaded documents + checksums), verified restore with a safety backup, rotation.
- Hardened macOS sandbox for learner code, with canary tests and honest limits.
- 118 backend tests, 25 Playwright journeys and a teaching-quality evaluation harness.

## Technology stack

- **Backend:** Python 3.12+ (CI 3.12; also verified on 3.15), FastAPI, Pydantic, raw `sqlite3` with SQLite FTS5, versioned SQL migrations.
- **Frontend:** React 18, TypeScript (strict, unused-symbol checks), Vite, Tailwind CSS, Lucide icons, React Router 7, Mermaid (lazy-loaded for diagrams).
- **AI:** Ollama with Qwen 3.5 9B for reasoning/teaching and EmbeddingGemma for embeddings; no cloud provider.
- **Scheduling:** FSRS-6 via the official `fsrs` package, orchestrated by Python.
- **Testing:** pytest, Playwright (Chrome locally / Chromium in CI), a deterministic Ollama test double.

## Architecture

```
Browser (React/TS/Tailwind)
   │ HTTP, same origin, 127.0.0.1 only
   ▼
FastAPI routers → services → SQLite (WAL, FTS5)
   │                 ├── memory engine · FSRS · mastery engine
   │                 ├── capability + tool registries · sandbox
   │                 └── IELTS / books / question bank
   │ HTTP to 127.0.0.1:11434 only
   ▼
Ollama: qwen3.5:9b · embeddinggemma
```

Qwen reasons and writes; Python validates inputs, computes scores and dates, enforces permissions, persists state and executes tools. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Project structure

```
backend/
  app/
    main.py            FastAPI app, error mapping, SPA serving
    config.py          paths, name/version, defaults
    db.py              SQLite connection and migrations
    migrations/        append-only SQL migrations
    routers/           HTTP endpoints by domain
    services/          teaching, memory, mastery, books, questions, IELTS…
    tools/             typed tools exposed to the local model
  tests/               pytest suite + Ollama test double
  evals/               teaching-quality evaluation harness
frontend/
  src/                 React app (pages, components, context, lib)
  e2e/                 Playwright journeys
  playwright.config.ts
docs/                  architecture, guides, database, tools, backup, limits
start.sh / stop.sh     daily run scripts
data/                  your database, uploads, backups, logs (git-ignored)
```

## Prerequisites

- macOS (primary) or Linux
- Python 3.12+ (verified on 3.12 and 3.15)
- Node.js 20+ and npm (to build the UI)
- [Ollama](https://ollama.com) with the models:
  ```bash
  ollama pull qwen3.5:9b
  ollama pull embeddinggemma
  ```
- ~8 GB free disk for models; 16 GB RAM recommended

## Installation

```bash
git clone <your-repo-url> Leaner-Agent
cd Leaner-Agent
./start.sh
```

`start.sh` creates `.venv`, installs runtime dependencies, installs frontend packages when needed, builds the UI, checks Ollama and starts the server on `127.0.0.1:8000`.

For development:

```bash
./.venv/bin/pip install -r backend/requirements-dev.txt
cd frontend && npm install
```

## Configuration

Optional settings live in `.env` (copy [`.env.example`](.env.example)):

| Variable | Default | Meaning |
|---|---|---|
| `LEARNER_DATA_DIR` | `./data` | Database, uploads, backups, logs |
| `LEARNER_OLLAMA_URL` | `http://127.0.0.1:11434` | Local Ollama endpoint |
| `LEARNER_CHAT_MODEL` | `qwen3.5:9b` | Default chat model |
| `LEARNER_EMBED_MODEL` | `embeddinggemma:latest` | Default embedding model |
| `LEARNER_CONTEXT_WINDOW` | `8192` | Default context |

Model, context, temperature, reasoning mode and retention are also editable in Settings. No cloud provider can be configured.

## Running

```bash
./start.sh            # http://127.0.0.1:8000
./stop.sh
./start.sh --dev      # Vite UI at http://127.0.0.1:5173 with hot reload
```

The server binds to loopback only. Do not expose it to a network.

## Using the application

First launch offers a guided tour, an IELTS start, or a general project. Typical flow:

1. Create a project with a measurable objective.
2. Run a diagnostic, then generate a roadmap.
3. Generate a Mastery Path and work its nodes.
4. Study in the teaching room; use hints deliberately.
5. Practice, review due cards, inspect mistakes.
6. Check analytics; plan the next day/week.

Detailed guides: [Getting started](docs/GETTING_STARTED.md) · [User guide](docs/USER_GUIDE.md) · [IELTS walkthrough](docs/IELTS_ACADEMIC_WALKTHROUGH.md) · [Mastery Paths](docs/MASTERY_PATH_GUIDE.md). The Help page renders these in-app.

## Testing

```bash
# Backend (offline, disposable databases)
cd backend && ../.venv/bin/python -m pytest -q

# Browser journeys (Chrome locally; Chromium in CI)
cd frontend && npm run build && npx playwright test

# Teaching-quality evaluation (local model)
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --offline
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode fast --report docs/EVALUATION_REPORT.md
```

CI (`.github/workflows/ci.yml`) runs the backend tests on Python 3.12, the frontend typecheck/build and the Playwright suite with Chromium.

## API documentation

Interactive OpenAPI docs are served locally at **http://127.0.0.1:8000/api/docs** (schema at `/api/openapi.json`).

## Database and migrations

SQLite at `data/learner.db` (WAL, foreign keys). Migrations are append-only SQL files in `backend/app/migrations/`, applied automatically at startup and tracked with `PRAGMA user_version`. Never edit an applied migration; add a new one. See [docs/DATABASE.md](docs/DATABASE.md) and [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md).

## Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md). Common cases: Ollama not running, a missing model, port 8000 occupied (the start script refuses to attach to a foreign process), or the UI needing a rebuild.

## Known limitations

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md). Highlights: single-user with no authentication (loopback only); open-ended grading by a 9B model is fallible; mastery and IELTS bands are estimates, not measurement; pronunciation cannot be assessed from text; the sandbox is defence in depth, not certified isolation; mock exams are practice structures.

## Future improvements

- Scheduled backups and a restore drill.
- Speech-to-text/text-to-speech for speaking practice (local models only).
- OCR and EPUB ingestion.
- Better mastery estimation with uncertainty.
- Deeper IELTS band calibration and more subject modules.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Do not add cloud services, telemetry or remote assets. Security reports: [SECURITY.md](SECURITY.md).

## License

MIT License © 2026 Manish Wagle. See [LICENSE](LICENSE).

Third-party libraries and models keep their own licenses; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Model weights are not
distributed with this repository - they are downloaded separately through
Ollama, and EmbeddingGemma is governed by the Gemma Terms of Use, not MIT.
