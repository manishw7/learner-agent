# Technical handoff — Learner Agent (first prototype)

## 1. Overview

Learner Agent is a local-first personal AI learning environment built at
`/Users/manishwagle/Desktop/Leaner-Agent` (the directory name is intentionally
spelled "Leaner" as requested). It is a complete new project with its own git
repository, architecture, SQLite database and memory engine.

It combines multi-project learning workspaces, a cold-start diagnostic, a
diagnostic-driven editable curriculum, a Socratic teaching room with nine modes
and four hint levels, a practice centre (quizzes, math, sandboxed coding,
language/IELTS/GRE roleplay, case studies), an FSRS-6 spaced-repetition system, a
mistake journal, a local knowledge library with cited retrieval, decision
simulations with prediction-before-revelation, deterministic analytics and a
proactive daily planner.

All inference is local through Ollama (`qwen3.5:9b` for reasoning/teaching,
`embeddinggemma:latest` for embeddings). Python performs every deterministic
operation: scoring, scheduling dates, validation, persistence and tool
execution. There is no cloud model, telemetry or hosted database.

## 2. Project structure

```
Leaner-Agent/
├── start.sh / stop.sh            daily run scripts (127.0.0.1 only)
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py               FastAPI app, exception mapping, SPA serving
│   │   ├── config.py             all paths under the project data dir
│   │   ├── db.py                 SQLite connection, WAL, atomic migrations
│   │   ├── deps.py               request-scoped DB dependency
│   │   ├── migrations/           001_init.sql, 002_session_lesson.sql
│   │   ├── routers/              14 HTTP routers by domain
│   │   ├── services/             19 modules: ollama, llm, memory, retrieval,
│   │   │                         embeddings, teaching, curriculum, diagnostic,
│   │   │                         practice, flashcards, mistakes, simulations,
│   │   │                         library, planner, analytics, project, xp,
│   │   │                         computation, sandbox
│   │   └── tools/                typed registry + 7 tool modules (20 tools)
│   └── tests/                    34 offline tests + live_llm_check.py
├── frontend/
│   ├── package.json / vite / tailwind / tsconfig
│   └── src/
│       ├── App.tsx               routes
│       ├── context/AppContext.tsx theme, projects, toasts, panel state
│       ├── components/           layout (shell/sidebar/topbar/context panel/
│       │                         command palette), ui primitives, learning
│       │                         components (daily plan, diagnostic flow)
│       ├── hooks/useCurrentProject.ts
│       ├── lib/                  api client, types, utils
│       └── pages/                14 pages
├── docs/                         architecture, database, tools, setup,
│                                 troubleshooting, backup, methodology, limits
└── data/                         learner.db, uploads, backups, logs (git-ignored)
```

## 3. Architecture

```
Browser (React/TS/Tailwind, Vite build served by FastAPI)
   │  HTTP same-origin, 127.0.0.1 only
   ▼
FastAPI routers → services → SQLite (WAL, FTS5, 40 tables)
   │
   ├── memory engine (6 layers, hybrid FTS5 + cosine + recency + importance)
   ├── tool registry (20 typed tools, validated + logged)
   ├── FSRS-6 scheduler (Python owns every review date)
   └── sandboxed Python (separate process, rlimits, timeout, network deny)
   │ HTTP to 127.0.0.1:11434 only
   ▼
Ollama: qwen3.5:9b (reasoning/teaching) · embeddinggemma (768-d vectors)
```

Key decisions: raw `sqlite3` with explicit SQL and versioned migrations instead of
an ORM; the official `fsrs` package for scheduling; no vector database (float32
blobs in SQLite, cosine ranked in Python); two-stage curriculum generation to
survive a 9B model's output limits; non-streaming model turns for reliable tool
loops; one process serving both API and built UI in production.

Request flow for teaching: UI message → project snapshot + lesson + retrieved
memories + library excerpts → mode/hint system prompt → Qwen → optional bounded
tool calls (max 4) → validated execution → final answer persisted with metadata.

## 4. Frontend

Design system: dark-first CSS-variable theme with a functional light mode,
system font stack (no remote fonts), Tailwind, Lucide icons, serif display face
for headings, custom accessible primitives (buttons, cards, modals, tabs, badges,
progress, markdown renderer, SVG charts).

Pages:
1. **Dashboard** — greeting, time-budgeted daily plan, streak/level/due/gaps stats, activity strip, project cards, recent sessions and mistakes.
2. **Today's learning** — full daily plan with a 15/30/45/60-minute budget, momentum, today's numbers, achievements.
3. **Projects** — project grid with stats, guided creation dialog with examples, live feasibility check, archive/restore/delete.
4. **Project workspace** — learning contract, mastery ring, stats, plan, quick actions, roadmap snapshot, sessions, linked projects, edit/archive/delete.
5. **Curriculum** — roadmap tab (accordion modules, lesson viewer/editor, AI lesson writing, manual lessons, module status) and diagnostic tab (full guided flow with confidence, hints, feedback, summary, roadmap generation).
6. **Teaching room** — session list/create, nine modes, four hint levels, chat with Markdown, tool-call badges, end-session summary.
7. **Practice centre** — exercise builder (15 kinds), generated prompts, code run in sandbox, submission results, attempts history.
8. **Review centre** — FSRS queue with reveal, Again/Hard/Good/Easy, keyboard shortcuts, session tally, counters.
9. **Flashcards** — card bank with filters/search, create/edit/delete, AI generation, TSV/JSON export.
10. **Knowledge library** — upload/processing status, document viewer with page refs, hybrid search, notes/study guides.
11. **Mistake journal** — pattern summary, open/resolved/all filters, full mistake details, retest, resolution, edit, delete, card creation, CSV/JSON export.
12. **Simulations** — scenario creation, briefing, commit form (decision, expected outcome, risks, missing info), revealed outcome and coach feedback, previous attempts.
13. **Analytics** — mastery/accuracy/due/verified stats, review and practice charts, calibration table, hint dependence, module mastery, mistake categories, four-evidence legend.
14. **Settings** — Ollama/model status, model and context controls, privacy facts, backup/verify/restore, tool registry table, appearance, about.
15. **Memory & profile** (extra, reachable from sidebar) — memory layers, filters, manual add, edit/delete/export, profile and preferences.
16. **Command palette** (⌘K) and collapsible contextual right panel across the app.

## 5. AI capabilities

20 registered tools (19 exposed to Qwen; `list_projects` API-only):
`get_project_context`, `update_project`, `search_memory`, `save_memory`,
`save_mistake`, `update_learner_profile`, `get_related_notes`,
`get_next_learning_task`, `get_lesson_content`, `evaluate_answer`,
`generate_flashcards`, `run_python`, `get_due_reviews`, `schedule_reassessment`,
`search_documents`, `read_document_section`, `create_study_note`, `calculate`,
`verify_numeric_answer`, `list_projects`.

Each has a Pydantic schema, explicit permission (`read`/`write`/`execute`),
project scoping from server state (never a model-supplied project id), logging to
`tool_logs`, and error feedback to the model instead of a crashed turn. The tool
loop is capped and falls back to a final no-tools answer. Destructive operations
are UI-only and require confirmation.

## 6. Learning methodology

- **Diagnostic**: written questions, stored verbatim answers, confidence, hints used. Python classifies `independent` / `with_hint` / `unsolved` from overlap and actual hint usage; Qwen only writes questions and qualitative feedback.
- **Curriculum**: modules from objective + diagnostic + memories + library; lesson outlines in a second smaller call; deterministic scaffold if the model fails; editable; only one active version.
- **Hints**: four recorded levels (direction, guided reasoning, simpler example, full explanation + fresh check).
- **Modes**: nine behaviours, from Socratic to closed-book exam (tools/hints disabled).
- **Practice**: numeric answers checked by Python, code by hidden assert tests in the sandbox, open answers by rubric with reference answer shown.
- **FSRS**: official FSRS-6 implementation, desired retention 0.9, no fuzzing; every rating persisted with card state and review log.
- **Mistakes**: original task/answer/confidence/reasoning/correction/hint/category/concepts/retest; patterns drive planning.
- **Simulations**: decision, predicted outcome, risks, missing information committed before the outcome is revealed; basis labelled fictional or source.
- **Analytics honesty**: self-reported confidence, observed accuracy, AI-estimated mastery and independently verified assessment are displayed separately. Lesson completion never implies mastery.
- **Planner**: deterministic priorities (due/overdue reviews, open mistakes, next lesson, missing roadmap/diagnostic, first practice, independent assessment) fitted to the available minutes with explained reasons.
- **XP** only for reviews, independent practice, simulations and corrected mistakes, never chat volume.

## 7. Memory architecture

Fresh project-owned SQLite (`data/learner.db`), WAL, foreign keys, FTS5.
Layers: learner profile, project, episodic, semantic, mistake, procedural.
Memories are embedded locally on write when EmbeddingGemma is available;
retrieval combines FTS5 rank, cosine similarity, recency decay and importance,
scoped to the project plus global learner memories. Cross-project retrieval
requires both an explicit `project_links` row and an opt-in flag. Documents and
notes feed a separate chunk-level index with page/section citations. Every
memory can be viewed, edited, exported or deleted in the UI. The implementation
is new; nothing from the reference ChatBot project was read, imported or copied.

## 8. Hardware and performance

Machine: MacBook Pro, Apple M1 Pro, 16 GB unified memory, macOS, Ollama.
Models actually used: `qwen3.5:9b` (6.55 GB on disk) and `embeddinggemma:latest`
(0.62 GB); embeddings are 768-dimensional.

Observed wall-clock times on this machine (single runs, not a benchmark):
- Curriculum roadmap with thinking enabled: 266.8 s (5 modules).
- Lesson generation with thinking enabled: 158 s.
- Teaching reply with thinking enabled: ~40 s.
- After explicitly disabling Qwen's hidden thinking (now the default): diagnostic question generation 10 s, answer feedback 5 s, exercise generation 11 s, simulation generation 23 s, a tool-calling round trip 4 s.
- Embedding call including first model load: ~7.8 s.
- Curriculum regeneration from a finished diagnostic: 168 s.

No out-of-memory failure occurred. No tokens/second benchmark was measured, so
none is claimed.

## 9. Privacy and offline operation

- Server binds `127.0.0.1`; CORS allows only local Vite origins in development.
- No cloud LLM provider exists in the code; no telemetry or analytics library; no external fonts, CDNs or remote assets (system fonts, bundled npm code).
- All personal data lives under the project `data/` directory; uploaded documents are stored locally with generated names.
- Browser resource audit of the running app: 10 resources, every host `127.0.0.1:8000`, zero external resources.
- Network calls are limited to the local UI origin and the local Ollama server (`127.0.0.1:11434` by default).
- Offline behaviour was tested by pointing the test suite at an unreachable Ollama port and confirming deterministic features still work and AI features fail with explicit errors. The machine's internet was **not** physically disconnected, so that part is indirect evidence.

## 10. Test results

Automated (offline, deterministic): **34 passed** (`cd backend && ../.venv/bin/python -m pytest -q`). Coverage includes project CRUD/isolation/archive, context and planning, FSRS review persistence and ordering, mistake→card conversion, numeric/code/sandbox verification, unsafe expression rejection, sandbox timeout, library upload/chunk/search/delete, unsupported uploads, notes, backup/verify/restore roundtrip with traversal rejection, settings validation, memory ranking/isolation, diagnostic scoring helpers, analytics contract, XP levels, restart persistence, command search and tool catalog.

Live checks with the real local models:
- Ollama reachable; both configured models installed; 768-d embeddings returned.
- Browser teaching session: Socratic reply with one question; hint level 1 produced a direction-only hint and was recorded on the message.
- Curriculum generation: 5 modules persisted; curriculum from a completed diagnostic: v2, `source=diagnostic`, 5 targeted modules.
- Lesson generation persisted Markdown with takeaways.
- Diagnostic run completed with original attempts stored; summary produced.
- Practice: generated quiz; one answer graded 1.0 with XP; a second, flawed generated question was correctly criticised by the grader, scored 0, and created a mistake with a retest.
- Simulation: generated and attempted; outcome revealed only after commit; decision-quality score 0.4 with specific feedback.
- Teaching tool calling: Qwen requested `calculate`, Python evaluated `(17*23)+5 = 396`, and the model used the result.
- Session end produced an episodic summary in the local database.
- UI flows exercised in the in-app browser: project creation with feasibility warning, flashcard create/review, notes, command palette, project switcher, all page renders, full diagnostic, practice, simulation; no console errors on page loads. One browser-automation call exceeded the harness's 60 s limit while its page-side script completed; the state was inspected rather than the action repeated.
- Fresh-install check after deleting the database and built UI: `./start.sh` rebuilt the frontend, recreated and migrated the database, and `/api/health` returned ok with zero projects.

Acceptance mapping: A pass; B pass; C pass (automated isolation); D pass; E pass; F pass; G pass; H pass; I pass; J pass (server restart and a second app instance); K partial (no physical network disconnect; indirect evidence); L pass for local-only networking/binding, with the single-user no-auth caveat; M pass.

## 11. Implemented versus incomplete

**Fully functional:** project management and isolation, curriculum generation/editing, lesson generation/editing, diagnostics, teaching modes and hint levels, sessions and memory summaries, practice of 15 kinds with three grading paths, sandboxed code, FSRS review centre and exports, mistake journal and patterns, knowledge library (PDF/DOCX/PPTX/MD/TXT/CSV/HTML/code) with citations and optional embeddings, notes, simulations, analytics, planner/dashboard, memory management, settings and local model status, backup/restore, command palette, XP/levels/streaks/achievements.

**Partially functional:** mastery is an estimate, not measurement; prose grading by a 9B model is fallible; document embedding is capped at 400 chunks; IELTS/GRE/language kinds are prompt-driven rather than formal exam engines; simulation grounding depends on the library; no token streaming or cancellation; backups exclude original uploads; offline mode is verified indirectly.

**Not implemented:** speech input/output, OCR for scanned PDFs, internet research, multi-user authentication, Anki `.apkg`, mobile app, background work while the app is closed, multi-device sync.

## 12. Running the application

```bash
cd /Users/manishwagle/Desktop/Leaner-Agent
./start.sh                 # http://127.0.0.1:8000  · docs at /api/docs
./stop.sh
./start.sh --dev           # Vite UI on 127.0.0.1:5173 + API on :8000
cd backend && ../.venv/bin/python -m pytest -q
```

Prerequisites: Python 3.11+, Node 18+ for building the UI, Ollama with
`qwen3.5:9b` and `embeddinggemma`. Models are never downloaded automatically.

## 13. Known limitations

See `docs/KNOWN_LIMITATIONS.md` for the full list. The most important: no auth
(local-only by design), fallible LLM grading of prose, estimated mastery,
non-streaming replies, no OCR, embedding cap, sandbox is educational rather than
a hardened boundary (memory rlimit best-effort on macOS), database-only backups,
and no speech support.

## 14. Next development iteration

1. Token streaming with cancellation, without breaking the tool loop.
2. A proper evaluation harness for diagnostic/curriculum/exercise quality, with human review.
3. Formal exam rubrics (IELTS band descriptors, GRE timing) instead of generic prompts.
4. Backup as a single archive including uploads, with automated rotation.
5. Background/deferred embedding indexing so memory writes never compete with chat inference.
6. Playwright end-to-end tests for the UI flows exercised manually here.
7. OCR and EPUB ingestion.
8. Cross-project insights that still respect isolation.
9. Optional authenticated mode if the user ever wants to expose it beyond localhost.
10. Better mastery estimation (evidence-weighted, with uncertainty shown).

## 15. ChatGPT handoff

Essential context for an independent review:

- Location: `/Users/manishwagle/Desktop/Leaner-Agent`; standalone git repo; no dependency on other projects on the machine.
- Stack: FastAPI + raw SQLite + Pydantic; React 18 + TypeScript + Vite + Tailwind + Lucide; Ollama for Qwen 3.5 9B and EmbeddingGemma; FSRS-6 via the `fsrs` package.
- Deterministic split: Python owns validation, scoring, dates, FSRS, sandboxing, persistence; Qwen owns language, explanation and roadmap drafting.
- Entry points: `backend/app/main.py`, `backend/app/services/`, `backend/app/tools/`, `frontend/src/App.tsx`, `frontend/src/pages/`, migrations in `backend/app/migrations/`.
- Data model is documented in `docs/DATABASE.md`; tool surface in `docs/TOOLS.md`; design decisions in `docs/ARCHITECTURE.md`.
- Test command: `cd backend && ../.venv/bin/python -m pytest -q` (34 passing). Live model script: `backend/tests/live_llm_check.py`.
- Questions worth reviewing: whether the tool surface is too large for a 9B model; whether FSRS state persisted as a JSON blob plus denormalised columns is the right trade-off; whether the teaching prompt enforces enough Socratic discipline; whether mastery estimates are labelled clearly enough; whether the sandbox is honest about its limits; whether the two-stage curriculum generation is the right reliability trade-off; and what should be prioritised before daily use.

Please share this report with ChatGPT for an independent review and the next implementation iteration.
