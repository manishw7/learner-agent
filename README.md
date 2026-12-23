# Learner Agent

### Your local-first AI learning OS.

An intelligent learning environment for planning, tutoring, reading, practice, research and skill development, powered by local AI models.

![Learner Agent Dashboard](docs/images/learner-agent-dashboard.png)

*The Learner Agent dashboard: today's plan, momentum and the project context panel.*

Learner Agent is not a chatbot wrapper. It keeps a persistent learner model - projects, memories, mistakes, mastery evidence and review history - teaches through structured modes, verifies what Python can verify exactly, and works toward making you independent of the AI.

## Product philosophy

- **Local by default.** Inference goes to your own Ollama server; learning data lives in one SQLite database in this folder. No account, cloud model, telemetry or remote assets.
- **Evidence over vibes.** Diagnostic outcomes are classified in Python, mastery is capped until enough evidence exists, and AI-estimated mastery is always shown separately from independently verified assessment.
- **Effortful learning.** Active recall, spaced repetition, Socratic questioning, hint levels that are recorded, mistake retests and simulations that make you decide before you see the outcome.
- **Honest about the AI.** A 9B local model can be wrong, and its estimates are estimates. The app shows its evidence and never claims official IELTS scores or scientifically validated mastery.

## Core features

**Learning structure**
- Multiple independent projects with objectives, deadlines and weekly time budgets.
- Cold-start diagnostics that preserve your original answers and confidence.
- Diagnostic-driven, editable curricula with lessons written on demand.
- **Mastery Paths**: editable prerequisite graphs with evidence-based status.
- **Interactive books** generated section by section from your own documents, with validated citations.
- Fast/Deep reasoning modes, switchable globally or per teaching message.

**Teaching and practice**
- Teaching room with nine modes, four progressive hint levels, streaming, cancellation and tool activity.
- Practice engine: quizzes, exact-checked math, sandboxed coding, language dialogues, IELTS/GRE-style tasks, case studies, interviews and teach-back.
- Simulations that withhold the outcome until you commit to a decision, prediction, risks and missing information.
- Solve (Python-verified), Local Research (cited over your library) and Visualize (safe diagrams; never generated HTML/JS).

**Memory and retention**
- Six memory layers with hybrid FTS5 + embedding retrieval and an inspectable evidence trail.
- FSRS-6 spaced repetition (Python owns every review date), flashcards, review centre and exports.
- Mistake journal with corrections, retests and recurring-pattern analysis.
- Question Bank for complex questions, separate from flashcards.

**Knowledge**
- Local library for PDF, DOCX, PPTX, Markdown, TXT, CSV, HTML, code and audio, preserving page/section references.
- Immersive split-screen reading, highlights and a selection-aware Little Tutor.
- Skills and personas as approved local Markdown.

**IELTS Academic**
- A dedicated workspace with a nine-branch mastery path, criterion-based writing feedback, text-based speaking practice, reading/listening generation, revision cards, a weekly plan and a timed mock structure.
- Bands are AI-estimated practice feedback - never an official IELTS score. Pronunciation cannot be assessed from text.

**Insights and trust**
- Analytics that separate self-reported confidence, observed accuracy, AI-estimated mastery and verified assessment.
- A deterministic daily planner that explains every recommendation.
- Complete verified backups, a hardened sandbox, 118 backend tests, 26 browser journeys and a teaching-quality evaluation harness.

## Screenshots

![Mastery Path](docs/images/learner-agent-mastery-path.png)

*Mastery Path: a prerequisite graph where evidence - not lesson completion - drives status.*

![Immersive Reading](docs/images/learner-agent-immersive-reading.png)

*Immersive Reading: the source stays visible while Little Tutor explains the selected passage.*

![Question Bank](docs/images/learner-agent-question-bank.png)

*Question Bank: complex questions with attempts and review status, separate from flashcards.*

![IELTS writing feedback](docs/images/learner-agent-ielts-writing.png)

*IELTS Academic: criterion-level estimated bands with evidence, corrections and next steps.*

![Local research](docs/images/learner-agent-local-research.png)

*Local Research: a structured report with traceable citations over the learner's own library.*

Screenshots come from the real application running against a disposable demo database with synthetic data.

## Technology stack

- **Backend:** Python 3.12+ (verified on 3.12 and 3.15), FastAPI, Pydantic, raw `sqlite3` with SQLite FTS5, versioned SQL migrations.
- **Frontend:** React 18, TypeScript (strict, unused-symbol checks), Vite, Tailwind CSS, Lucide icons, React Router 7, Mermaid (lazy-loaded).
- **AI:** Ollama with Qwen 3.5 9B and EmbeddingGemma; no cloud provider.
- **Scheduling:** FSRS-6 via the official `fsrs` package, orchestrated by Python.
- **Testing:** pytest, Playwright (Chrome locally, Chromium in CI), a deterministic Ollama test double.

## System architecture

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

Qwen reasons and writes; Python validates inputs, computes scores and dates, enforces permissions, persists state and executes tools. More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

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
docs/                  architecture, guides, database, tools, backup, images
start.sh / stop.sh     daily run scripts
data/                  your database, uploads, backups, logs (git-ignored)
```

## Prerequisites

- macOS (primary; Linux works with a reduced sandbox) with Apple silicon recommended
- Python 3.12+
- Node.js 20+ and npm (to build the UI)
- Ollama with the two models below
- About 8 GB free disk for models; 16 GB RAM recommended

## Installation on macOS

```bash
# 1. Tooling (Homebrew example; installers from the official sites also work)
brew install python@3.12 node
# Ollama: https://ollama.com/download  (or: brew install ollama)

# 2. The project
git clone <your-repo-url> Leaner-Agent
cd Leaner-Agent

# 3. Everything else
./start.sh
```

`./start.sh` creates `.venv`, installs runtime dependencies, installs frontend packages when needed, builds the UI, checks Ollama and starts the server at http://127.0.0.1:8000.

## Python environment setup

`start.sh` automates this, or manually:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
# for tests and development:
pip install -r backend/requirements-dev.txt
```

## Node.js and frontend setup

```bash
cd frontend
npm install
npm run build      # production assets served by the backend
npm run dev        # optional: hot-reloading dev UI on 127.0.0.1:5173
```

## Ollama installation

Install Ollama for macOS from <https://ollama.com/download> (or Homebrew), then make sure the local server is running:

```bash
ollama serve
```

The app only ever connects to `127.0.0.1:11434` by default. It never falls back to a cloud model.

## Qwen 3.5 9B setup

```bash
ollama pull qwen3.5:9b
```

This is the default teaching/reasoning model. You can select a different installed model in Settings. Model weights are not included in this repository.

## EmbeddingGemma setup

```bash
ollama pull embeddinggemma
```

Used for semantic memory and document retrieval. Without it, retrieval falls back to keyword search and documents are marked "text search only". EmbeddingGemma is governed by the Gemma Terms of Use, not this project's MIT license.

## Environment configuration

Optional; copy `.env.example` to `.env`:

| Variable | Default | Meaning |
|---|---|---|
| `LEARNER_DATA_DIR` | `./data` | Database, uploads, backups, logs |
| `LEARNER_OLLAMA_URL` | `http://127.0.0.1:11434` | Local Ollama endpoint |
| `LEARNER_CHAT_MODEL` | `qwen3.5:9b` | Default chat model |
| `LEARNER_EMBED_MODEL` | `embeddinggemma:latest` | Default embedding model |
| `LEARNER_CONTEXT_WINDOW` | `8192` | Default context size |

Models, context, temperature, reasoning mode and backup retention are also editable in the app's Settings.

## Database initialization

Nothing to do: on first start the app creates `data/learner.db` and applies all migrations (currently four) automatically. The database is WAL-mode SQLite with FTS5. See [docs/DATABASE.md](docs/DATABASE.md). Migrations are append-only; never edit an applied one.

## Startup and shutdown

```bash
./start.sh          # http://127.0.0.1:8000
./start.sh --dev    # Vite UI on 127.0.0.1:5173 + API on :8000
./stop.sh
```

The server binds to loopback only. Do not expose it to a network.

## Usage guide

1. Create a project with a measurable objective.
2. Run a diagnostic, then generate a roadmap.
3. Generate a Mastery Path and work its nodes.
4. Study in the teaching room; use hints deliberately.
5. Practice, review due cards, inspect mistakes.
6. Check analytics and plan the next day/week.

In-app guides: [Getting started](docs/GETTING_STARTED.md) · [User guide](docs/USER_GUIDE.md) · [IELTS walkthrough](docs/IELTS_ACADEMIC_WALKTHROUGH.md) · [Mastery Paths](docs/MASTERY_PATH_GUIDE.md). The Help page renders them inside the app.

## Running tests

```bash
# Backend (offline, disposable databases): 118 tests
cd backend && ../.venv/bin/python -m pytest -q

# Browser journeys: 26 tests (Chrome locally; Chromium in CI)
cd frontend && npm run build && npx playwright test

# Teaching-quality evaluation against the local model
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --offline
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode fast --report docs/EVALUATION_REPORT.md
```

CI (`.github/workflows/ci.yml`) runs backend tests on Python 3.12, the frontend typecheck/build, and the Playwright suite with Chromium. Its current status is visible in the repository's Actions tab.

## Backup and restoration

Settings → **Backup & restore** creates a complete archive: the SQLite database plus uploaded documents and a manifest with SHA-256 checksums. Backups are verified before restore, restores require confirmation and always create a safety backup, and old backups rotate. Details and manual procedures: [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md).

## Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md). Common cases: Ollama not running, a missing model, port 8000 occupied (the start script refuses to attach to a foreign process), or a UI that needs rebuilding.

## Privacy and security

- The server binds to `127.0.0.1`; there is **no authentication** because it is a local single-user app. Never expose it to a network or the internet.
- No cloud inference, cloud database, hosted auth, telemetry, analytics or remote assets. The only network endpoint is your local Ollama server.
- Documents, conversations, mistakes, backups and model files stay under `data/` or Ollama's own directory; `data/` is git-ignored. Backups contain personal data and are written with owner-only permissions.
- Uploaded HTML/Markdown is served as plain text, archives are validated before restore, and learner code runs in a resource-limited macOS sandbox with network access denied.
- Report vulnerabilities privately per [SECURITY.md](SECURITY.md).

## Known limitations

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md). In short: single-user with no auth (loopback only); open-ended grading by a 9B model is fallible; mastery and IELTS bands are estimates, not measurement; pronunciation cannot be assessed from text; no local speech models are configured; the sandbox is defence in depth, not certified isolation; mock exams are practice structures.

**AI honesty:** AI-generated assessments, feedback and estimated mastery levels can be wrong. They are learning aids, not official certifications. IELTS feedback is AI-estimated and never an official examiner score.

## Roadmap

- Scheduled backups and a restore drill.
- Local speech-to-text/text-to-speech for speaking practice.
- OCR and EPUB ingestion.
- Mastery estimation with uncertainty.
- Deeper IELTS band calibration and more subject modules.
- Splitting the largest UI pages into focused components and major dependency upgrades (React 19, Tailwind 4, Vite 8).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Contributions must preserve the local-first, no-telemetry design.

## License

MIT License © 2026 Manish Wagle. See [LICENSE](LICENSE).

Dependencies and models keep their own licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Qwen 3.5 is distributed under Apache-2.0 (as reported by the local Ollama metadata) and EmbeddingGemma under the Gemma Terms of Use; neither model is distributed with this repository - they are downloaded separately through Ollama.
