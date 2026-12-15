# Database

One fresh SQLite database owned by this project: `data/learner.db` (WAL mode, foreign keys on, busy timeout 15s).

## Migrations

Versioned SQL files in `backend/app/migrations/`, applied in filename order inside a transaction and tracked with `PRAGMA user_version`.

| Version | File | Change |
|---|---|---|
| 1 | `001_init.sql` | Full initial schema, FTS indexes, triggers, default settings |
| 2 | `002_session_lesson.sql` | `sessions.lesson_id` link + index |
| 3 | `003_backup_indexing_reasoning.sql` | Document `content_hash`, `total_chunks`, `indexed_chunks`, `embedding_model` + index; `backup_retention` and `reasoning_mode` settings |
| 4 | `004_learning_platform.sql` | Capability runs, mastery paths/nodes/edges/evidence, books/chapters/sections/progress, reading sessions/highlights, questions/attempts, skills, project frameworks and framework attempts, `sessions.context` |

Adding a change: create `003_short_name.sql`, restart the app (or run the migration helper). Never edit an applied migration.

## Tables by domain

### Identity and configuration
- `settings` — key/value configuration (models, context window, temperature, tool limits).
- `learner_profile` — one row: display name, preferences JSON, goals JSON.

### Projects and curriculum
- `projects` — name, objective, levels, deadline, weekly minutes, status.
- `project_links` — explicit, user-approved cross-project links.
- `curricula` — versions; only one active per project. Old roadmaps are kept inactive.
- `modules` — objectives, prerequisites, order, status, mastery estimate + source.
- `lessons` — generated or manual material, kind, status, completion time.

### Teaching
- `sessions` — mode, title, timestamps, summary, optional lesson.
- `messages` — role, content, metadata (hint level, mode, tool calls).

### Diagnostic
- `diagnostic_runs` — status, summary, weaknesses/strengths.
- `diagnostic_items` — question, expected answer, *original* learner answer, confidence, outcome, hint level, feedback, misconception.

### Practice and mistakes
- `exercises` — generated task, expected answer, rubric, verification JSON (numeric value/tolerance, code tests, starter code).
- `attempts` — every submitted answer with score, feedback, hint level, independence flag.
- `mistakes` — task, wrong answer, confidence, reasoning, correction, error category, concepts, retest, review date, resolution.

### Spaced repetition
- `flashcards` — content, source, tags, serialized FSRS state, denormalized due/state/stability for queries.
- `reviews` — immutable review log: rating, timestamps, state before/after, interval, stability, difficulty.

### Knowledge library
- `documents` — metadata, stored path, status (`pending`, `processing`, `ready`, `text_only`, `partial`, `error`), content hash for duplicate detection, total/indexed chunk counts, embedding model.
- `chunks` — extracted text with page/section, mirrored into `chunk_fts`.

### Memory
- `memories` — layer (`learner`, `project`, `episodic`, `semantic`, `mistake`, `procedural`), content, importance, source, metadata.
- `embeddings` — owner type/id, project, model, dimension, float32 vector blob. Used for memories and chunks.
- `memory_fts` / `chunk_fts` — FTS5 (porter) mirrors maintained by triggers for memories/chunks.

### Learning platform (v4)
- `capability_runs` – capability name, status, input/output JSON, stages, duration, error.
- `mastery_paths`, `mastery_nodes`, `mastery_edges`, `mastery_evidence` – prerequisite graph and evidence.
- `books`, `book_chapters`, `book_sections`, `book_progress` – incremental study books with per-section citations.
- `reading_sessions`, `reading_highlights` – reading position, progress and saved passages.
- `questions`, `question_attempts` – the Question Bank, distinct from flashcards.
- `skills` – local Markdown skills/personas with approval state.
- `project_frameworks`, `framework_attempts` – IELTS configuration, baseline and graded attempts.

### Simulations and assessment
- `simulations` — briefing, decision prompt, hidden outcome, criteria, basis (`fictional`/`source`).
- `simulation_attempts` — committed prediction, expected outcome, risks, missing info, revealed outcome, score, feedback.
- `assessments` — independent verification records.

### Motivation and operations
- `xp_events`, `activity_days`, `notes`, `tool_logs`.

## Project isolation

Everything learning-related carries `project_id` and cascades on project deletion. Memory retrieval builds its scope from the requested project (plus global `learner` memories). Cross-project retrieval requires both an explicit `project_links` row *and* an opt-in flag.

## Backup

SQLite's online backup API, exposed at `POST /api/settings/backup`. See [BACKUP_RESTORE.md](BACKUP_RESTORE.md).
