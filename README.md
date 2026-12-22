# Learner Agent

A local-first personal AI learning OS: adaptive curricula, Socratic teaching, a mistake-aware memory engine, FSRS spaced repetition, grounded knowledge retrieval and honest learning analytics.

It runs entirely on your machine. Inference is local (Ollama + Qwen 3.5 9B), data is SQLite inside this folder, and no learning material or conversation is sent anywhere.

## What it does

- **Multiple learning projects** with isolated curricula, memories, mistakes and review queues. German, IELTS, GRE, deep learning, programming, research reading, communication: any subject you define.
- **Diagnostic first.** Cold-start questions preserve your original answers and confidence, then produce a weakness profile before any syllabus exists.
- **Personalised roadmap.** Qwen proposes modules and lessons from your objective and diagnostic; Python validates and stores them. The roadmap is editable.
- **Socratic teaching room** with nine real behavioural modes, four progressive hint levels, token streaming with cancellation, and visible tool activity.
- **Fast and Deep reasoning modes**, switchable globally or per teaching message, with an honest benchmark of the trade-off.
- **Practice engine**: quizzes, math with exact Python checking, coding in a sandbox, language dialogues, IELTS/GRE tasks, case studies, interviews, teach-back and more, with a pluggable subject-assessment framework.
- **Persistent memory in six layers** with project isolation, hybrid FTS5 + EmbeddingGemma retrieval, and full user control (view, edit, export, delete).
- **Mistake journal** that keeps your wrong answer, the correction and the retest, and surfaces recurring patterns.
- **FSRS-6 spaced repetition** scheduled by Python, with daily review queues and portable exports.
- **Knowledge library** for PDF, DOCX, PPTX, Markdown, TXT, CSV, HTML and code, with page/section citations and local embeddings.
- **Decision simulations** that withhold the outcome until you commit to a decision, a prediction, risks and missing information.
- **Analytics** that never conflate self-reported confidence, observed accuracy, AI-estimated mastery and independently verified performance.
- **Gamification** for real learning events: reviews, independent practice, corrected mistakes, assessments.
- **Capability layer** above the tool registry (chat, ask-questions, quiz, practice, exam, solve, local research, visualize, mastery path, course study, immersive reading) with persisted runs.
- **Mastery Paths**: editable prerequisite graphs of knowledge points with evidence-based status and FSRS-linked reviews.
- **Interactive books and immersive reading**: structured books from your documents with validated citations, split-screen reading and a selection-aware Little Tutor.
- **Question Bank**, **Skills & personas**, and an **IELTS Academic template** with a nine-branch mastery path, criterion-based writing/speaking feedback, reading/listening generation, revisions, a weekly plan and a timed mock structure.
- **Guided in-app tours** for the application and for IELTS preparation.
- **Complete local backups**: SQLite snapshot + uploaded documents + manifest with SHA-256 checksums, verified restore, rotation.

## Requirements

- macOS (built and tested on an Apple Silicon Mac; Linux should work with minor sandbox differences)
- Python 3.11+
- Node.js 18+ (only needed to build the frontend)
- [Ollama](https://ollama.com) with `qwen3.5:9b` and `embeddinggemma:latest`

```bash
ollama pull qwen3.5:9b
ollama pull embeddinggemma
```

The app never downloads models for you.

## Run

```bash
./start.sh        # builds what is missing, starts the local server
```

Open <http://127.0.0.1:8000>. Stop with:

```bash
./stop.sh
```

For frontend development with hot reload:

```bash
./start.sh --dev   # UI at http://127.0.0.1:5173, API at :8000
```

## First use

1. Create a project with a real objective ("hold a 20-minute German conversation at B2").
2. Open **Curriculum**, run the diagnostic if you want the plan to target actual gaps, then generate the roadmap.
3. Open a lesson and let the local model write it, or jump into the **Teaching room**.
4. Practice, review due cards, and check the **Mistake journal** when something breaks.
5. Use **Settings** to confirm the local model status and to make backups.

## Tests

```bash
./.venv/bin/pip install -r backend/requirements-dev.txt   # pytest for development
cd backend && ../.venv/bin/python -m pytest -q          # 118 offline backend tests
cd frontend && npx playwright test                      # 25 browser journeys (Chrome, stub model)
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --offline   # deterministic teaching evals
```

Live model evaluation (slow, needs Qwen running):

```bash
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode both --report docs/EVALUATION_REPORT.md
```

A live integration check:

```bash
PYTHONPATH=backend ./.venv/bin/python backend/tests/live_llm_check.py
```

## Project layout

```
backend/app/        FastAPI application
  routers/          HTTP endpoints per domain
  services/         teaching, memory, FSRS, diagnostics, library, planner…
  tools/            typed tool registry exposed to Qwen
  migrations/       versioned SQLite migrations
frontend/src/       React + TypeScript + Tailwind UI
docs/               architecture, database, tools, setup, backup, limitations
data/               your database, uploads and backups (git-ignored)
start.sh / stop.sh  daily run scripts
```

## Privacy

- Binds to `127.0.0.1` only. No hosted auth, no cloud database, no external LLM, no telemetry, no CDN assets.
- The only network calls are to your local Ollama server (and `127.0.0.1` for the UI).
- Optional internet research is **not** implemented; nothing silently reaches the internet.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Database](docs/DATABASE.md)
- [Tool registry](docs/TOOLS.md)
- [Local setup](docs/SETUP.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Backup and restore](docs/BACKUP_RESTORE.md)
- [Learning methodology](docs/LEARNING_METHODOLOGY.md)
- [Teaching-quality evaluation](docs/EVALUATION.md)
- [Measured performance](docs/PERFORMANCE.md)
- [Known limitations](docs/KNOWN_LIMITATIONS.md)

## Status

A functional second-iteration prototype: reliable local backups, a hardened sandbox, streaming with cancellation, a teaching-quality evaluation harness, and automated browser journeys. AI-dependent features degrade with explicit errors when Ollama is offline; deterministic features (reviews, scheduling, analytics, planning, text search, backup) keep working. See [known limitations](docs/KNOWN_LIMITATIONS.md) for the honest gaps.
