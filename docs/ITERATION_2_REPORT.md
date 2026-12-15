# Learner Agent · second iteration report

## 1. Audit findings

Repository: clean git tree at the start (commit `2b7a39f`), 121 tracked files, 34 backend tests passing. The existing docs and the first handoff report were read, then each claim was checked against the source.

Architecture verified: FastAPI + raw SQLite (WAL, FTS5, versioned migrations), 14 routers, 19 services, a 20-tool typed registry, FSRS-6 scheduling in Python, React/TS/Tailwind UI built to static assets and served by the backend on loopback.

Weaknesses found before changes:

- Backup was a database-only SQLite copy: no uploaded documents, no manifest, checksums, rotation, archive validation or post-restore verification.
- The sandbox profile was `(allow default)(deny network*)`: learner Python could read and write the whole home directory, including the app database, SSH keys and browser data, under the same user.
- Document embedding stopped at 400 chunks but documents could still be marked `ready` when only some chunks were embedded; there was no progress, retry or duplicate detection.
- Document paths were stored absolute, so a restored backup on a moved installation would not find its uploads.
- No streaming/cancellation, no configurable reasoning modes, no teaching-quality evaluation harness, no browser automation.
- Deep reasoning (once added) could spend the entire output budget on hidden thinking and return an empty visible answer; client cancellation of the streaming endpoint did not persist partial output.
- Rejected tool calls (unknown tool, malformed JSON, invalid arguments) were not logged.

## 2. Confirmed issues in the previous implementation

| Claim in the previous report | Verified reality | Status |
|---|---|---|
| "Backups and restores" | Database only; no uploads, manifest, checksums or rotation | Fixed |
| Sandbox is "educational, not hardened" | Correct, and weaker than described: filesystem was unrestricted | Fixed (strict Seatbelt profile + canaries) |
| Embedding cap 400 | Confirmed; also silently allowed `ready` status | Fixed (all chunks, progress, retry, honest status) |
| "Offline mode partial" | Accurate | Still partial (no physical disconnect) |
| "No streaming / no cancellation" | Accurate | Fixed |
| "Mastery is an estimate" | Accurate | Unchanged and still labelled |
| 34 backend tests | Verified | Now 70 |

## 3. Files modified

38 existing files modified and 40 added (`git diff 2b7a39f..HEAD`: 78 files, +5,135 / −303). Main areas:

- Backend: `routers/settings.py`, `routers/teaching.py`, `routers/library.py`, `routers/practice.py`, `routers/memory.py`, `services/sandbox.py`, `services/library.py`, `services/teaching.py`, `services/llm.py`, `services/ollama.py`, `services/memory.py`, `services/retrieval.py`, `services/embeddings.py`, `services/practice.py`, `services/curriculum.py`, `tools/registry.py`, `tools/practice_tools.py`, migration `003_backup_indexing_reasoning.sql`.
- New backend: `services/activity.py`, `services/assessments/` (7 modules), `evals/` (harness, cases, checks), `tests/ollama_stub.py`, and 6 new test modules.
- Frontend: `pages/TeachingRoom.tsx` (streaming/cancel/hint/reasoning), `pages/Settings.tsx` (reasoning, retention, backup deletion), `pages/Knowledge.tsx` (progress/retry/duplicates), `pages/Memory.tsx` (retrieval inspector), `pages/Practice.tsx` (assessment display), `components/layout/Sidebar.tsx`, `lib/api.ts`, `lib/types.ts`.
- Testing/docs: `playwright.config.ts`, `e2e/` (10 files), updated README and 8 documents, new EVALUATION/PERFORMANCE reports.

## 4. Backup and restoration improvements

- One `.zip` archive: consistent SQLite snapshot (online backup API, WAL-safe) + every uploaded document + `manifest.json` with format/schema version, timestamp, table counts and SHA-256 checksums for every file.
- Atomic creation: written to a `.part` file, then renamed. Permissions `0600`.
- Restore validates archive paths (absolute paths, `..`, drive prefixes, symlinks), file count/size bounds, checksums, SQLite integrity, required tables and schema compatibility before touching live data.
- Restores require explicit confirmation, always create a `pre-restore` safety backup, replace uploads with rollback protection, migrate forward if needed, run a post-restore integrity check and count restored uploads.
- Retention is configurable (default 10) and rotates only `learner-*` archives; backups can be deleted from the UI with confirmation. Legacy `.db` backups remain verifiable/restorable.
- Document storage is now relative to the uploads directory (legacy absolute paths still supported), so a backup is portable.
- Tests: 9 backup/settings tests, including backup → delete project data and upload → restore → verify project, note, document row, chunk text and the physical file; tampered archive rejection; path traversal rejection; rotation; confirmed deletion; legacy verification.

## 5. Security findings and remaining limitations

The audit confirmed the sandbox was not protecting personal files. The new Seatbelt profile uses default-allow with explicit denies for `/Users`, `/private/var/folders`, `/private/tmp`, `/tmp` and `/Volumes`, then re-allows only the per-run workdir (rule ordering is verified by canaries). Network is denied, the environment is minimal, and output goes to capped files. A resident-memory watchdog and process-group kill bound resources.

Canary tests prove: home-tree canary unreadable; app database unreadable; workdir writable; symlink escape blocked; parent environment secrets absent; network connect denied; child processes inherit the restrictions; output capped; runaway memory killed.

Remaining limits (documented): Seatbelt is deprecated by Apple; child processes are not forbidden (they inherit the sandbox); memory limits are best-effort on macOS; this is not a certified multi-tenant jail. If no OS sandbox exists, model-generated `run_python` is refused.

## 6. Teaching evaluation results

Harness: `backend/evals/`, 24 cases across categories A–L, recording model, settings, prompt version, response, verdict and latency. Deterministic checks where possible, Python verification for math, structured validation, real memory/tool harnesses, human-review flags for qualitative cases.

Latest full run (`docs/EVALUATION_REPORT.md`): **Fast 20/24 (83%)**, **Deep 15/17 (88% on its subset)**. Strong: factual (A), hints (D), curriculum relevance (E), math (G), memory (I), tools (J), independence (K). Genuine weaknesses and check findings:

- **C2 (German auxiliary):** the model claimed "Ich habe nach Berlin gegangen" is correct. It is wrong: movement uses `sein` ("Ich bin … gegangen"). A real model error, kept visible.
- **C1 (derivative correction):** the reply explains the flaw but does not state the general result `2x`; scored partial.
- **B2 (Socratic follow-up):** 174-word explanation that does not end with a question; too lecture-like.
- **B1 in Deep:** even with the expanded budget, hidden reasoning consumed everything and no visible answer was produced (the app now shows an explicit fallback instead of an empty bubble).
- **F1:** initially failed a leak heuristic; the recorded questions were sound ("larger or smaller" is a choice prompt), the check was refined and a recheck passes (`docs/EVAL_F1_RECHECK.md`).

Heuristic checks are marked as such; the report includes transcripts for human review and does not claim automated proof of teaching quality.

## 7. Fast versus Deep performance comparison

| Mode | Cases | Pass rate | Average latency | Notes |
|---|---|---|---|---|
| Fast | 24 | 83.3% | 8.2 s | hidden thinking disabled |
| Deep | 17 (subset) | 88.2% | 43.5 s | thinking enabled, expanded output budget |

Deep improves several reasoning-heavy cases but is ~5× slower and can still exhaust its budget. The first Deep run (before the budget fix) passed only 11/17, with four empty answers; expanding the budget and adding a non-empty fallback raised it to 15/17. Fast/Deep is a global setting and a per-message override in the teaching room; the UI recommends Deep for First Principles, Research and Exam modes but never switches silently.

## 8. Tool-calling evaluation

- 20 tools registered, 19 exposed. Tool schemas are unchanged; no merge was justified by the evidence (they serve distinct operations and Fast J cases all passed).
- J evaluation: 4/4 in Fast, 3/3 in Deep (calculator, due reviews, next task, safety harness).
- Duplicate identical calls in one turn are now served from a cache instead of executed twice; the model is told.
- Rejected calls (unknown tool, malformed JSON, invalid arguments) are logged with status `rejected`; handler exceptions with `error`.
- Tests cover unknown tools, malformed JSON, unsafe expressions, cross-project ids being ignored, no destructive tools exposed, consistent duplicate calls, missing entities and bounded loops with invalid-argument recovery.
- Project scoping comes from server state, never a model-supplied id.

## 9. Memory retrieval evaluation

I1/I2 passed in both modes. Cases cover relevant retrieval, cross-project exclusion, old-but-important mistakes, episodic-vs-semantic selection, global learner memory, and semantic retrieval via a paraphrase. Search results now include an `explain` object (FTS, vector, recency, importance, weights, project scope, match type) and the Memory page has a retrieval inspector. Vectors are filtered by the current embedding model so a model change cannot mix incomparable vectors.

The weighted formula was **not** changed: the evaluation did not show a failure that justified new weights. Repeated-mistake and confidence signals are represented through the mistake layer and importance; review history is handled by FSRS, not memory ranking. This is documented rather than tuned blindly.

## 10. Document indexing improvements

- Removed the 400-chunk cap. Indexing is incremental in batches of 16 with per-batch commits; memory holds only one batch.
- Persisted `total_chunks`, `indexed_chunks`, `embedding_model` and `content_hash` (migration 003); the UI shows a progress bar and exact counts.
- Honest statuses: `ready` only when every chunk is embedded, `partial` when some are, `text_only` when none, with the reason in `error`. Retry endpoint re-embeds without re-parsing.
- SHA-256 duplicate detection per project (with backfill for older documents).
- Page/section metadata preserved; test proves a 5.5 MB text document yields 9,000 chunks, all indexed with the stub (no truncation).
- Deletion removes chunks (cascading FTS) and their embeddings; a test verifies it.
- Indexing waits between batches while a tutoring turn is active (`services/activity.py`), so it cannot monopolise the model.

## 11. Playwright test results

16 browser journeys pass (`frontend/e2e/`, Chrome channel, Playwright 1.66, disposable data dir, deterministic Ollama stub):

1. first launch/dashboard shell; 2. command palette keyboard navigation; 3. theme persistence; 4. no external network requests; 5. mobile drawer navigation; 6. project creation via the guided dialog with feasibility warning; 7. project switcher; 8. full project list; 9. diagnostic → roadmap → lesson; 10. streaming Socratic exchange + hint + cancellation + session summary; 11. practice grading → mistake journal → resolve; 12. flashcard generation/review; 13. document upload/index/search; 14. simulation commit/reveal; 15. analytics evidence categories; 16. a second application process reading the same persisted data.

Every test also asserts there were no browser console errors, uncaught page errors or 5xx responses. The stub is a test double; model quality is covered by the evaluation harness instead.

## 12. Streaming implementation status

Implemented. `POST /api/sessions/{id}/messages/stream` returns SSE events (`meta`, `token`, `tool_start`, `tool_result`, `done`, `error`). Generation runs in a worker thread with its own SQLite connection; the async SSE reader detects client disconnect. On cancel the generator is closed, the partial answer is persisted once with `meta.cancelled`, and an aborted turn with no output removes the orphan user message. Tool activity is shown as chips; tool calls during streaming execute through the same validated registry. The non-streaming endpoint remains as a fallback. E2E verifies cancellation and that the user message appears exactly once after reload. Known limit: the worker may take until the next token to observe the stop.

## 13. Offline verification

- Code review: no cloud LLM, telemetry, analytics, remote fonts or CDN. The only outbound targets are `127.0.0.1` (Ollama, default) and the local UI origin.
- Runtime: a Playwright journey records every browser request across the dashboard and Settings and asserts all are on the local origin (passes).
- AI-offline behaviour: the backend test suite points Ollama at an unreachable port; deterministic features still work and AI features return explicit errors.
- `docs/HANDOFF.md` remains the first-iteration record.

The machine's internet was not physically disconnected during testing; offline claims are based on the above evidence, not on pulling a cable.

## 14. Remaining technical debt

- Qualitative eval checks are heuristics; they need periodic human review of transcripts.
- Deep mode is slow and can still hit the hidden-reasoning budget; a reasoning-aware retry or "reason less" prompt policy could help.
- The model can state confident falsehoods (the German auxiliary case); subject-specific retrieval/verification could reduce this.
- No cancellation of non-teaching generations (curriculum, exercise, simulation); no queued-job UI.
- Backups are manual (no scheduled backups), and restore is not coordinated with concurrent requests.
- Playwright depends on the local Chrome channel and a stub; no Safari/Firefox coverage.
- No OCR, speech, EPUB or Anki `.apkg` export.
- Single user with no authentication: correct for loopback, insufficient for anything else.

## 15. Recommended next development phase

Make the learning loop measurably better rather than wider:

1. **Model-output verification for language answers**: add a small, curated German grammar fact table or deterministic checks where possible, and surface "uncertain" instead of confident wrong rules.
2. **Socratic policy tuning**: reduce lecture length, require ending with one question, and evaluate with the existing B/C/L cases before/after.
3. **Deep-mode cost control**: adaptive budgets by task, a visible "reasoning took too long" retry, and a per-task recommendation backed by the eval data.
4. **Scheduled, rotating backups** with a restore drill in CI, plus locking during restore.
5. **Better mastery**: evidence-weighted estimates with uncertainty, fed by assessment results rather than module completion.
6. **Eval expansion**: more C/F cases across subjects, and a small human-graded rubric sample committed with the results.
7. Then expand subject modules (IELTS bands, GRE timing) using the new assessment registry.

Do not start a third development phase automatically; this is the proposed scope for review.
