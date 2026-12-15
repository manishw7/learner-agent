# Known limitations

An honest list for this first prototype.

## Platform and deployment
- Single-user app with **no authentication**. It must stay bound to `127.0.0.1`. Do not expose it to a network.
- macOS is the primary target. Linux works, but the sandbox network denial relies on macOS `sandbox-exec`; elsewhere the result reports `network_isolated: false`.
- No mobile app, no multi-device sync. Backups are manual files.

## AI behaviour
- Open-ended answers are graded by a 9B local model against a rubric; grading can be inconsistent. Numeric and code checks are deterministic, but prose grading is not.
- Diagnostic question quality and curriculum quality depend on the local model. The curriculum generator retries on truncation and falls back to deterministic lesson scaffolding, which is honest but generic.
- Tool calling is bounded and validated, but a 9B model still occasionally picks the wrong tool or malformed arguments. Errors are fed back and logged; they are not hidden.
- Teaching replies are **not streamed token by token**. You see a "thinking locally" state and then the complete answer. There is no cancel button for an in-flight generation.
- AI-heavy actions (roadmap, lesson, exercise generation) can take minutes on a 16 GB M1 Pro.
- Embeddings are generated at write time; the first call after model load can be slow.

## Knowledge library
- No OCR: scanned/image-only PDFs yield little or no text.
- No EPUB, audio or video ingestion.
- Embedding indexing is capped at 400 chunks per document; the rest remains keyword-searchable.
- Without EmbeddingGemma, search is FTS5 keyword matching only (clearly labelled in the UI).

## Learning features
- Mastery estimates are model-written or heuristic, not validated measurement. Only independent assessment scores are labelled verified.
- Anki export is a TSV file (front, back, tags), not a packaged `.apkg`.
- IELTS speaking and German dialogue are text-based; there is no speech recognition or synthesis.
- The simulation entity set is small: one scenario at a time, no branching aftermath beyond the graded attempt.
- Study-plan feasibility for language levels uses a rough CEFR hour reference; for other domains it only reports available hours.

## Python sandbox
- Educational isolation, not a hardened security boundary: separate process, isolated interpreter, temp cwd, rlimits, timeout, process-group kill, and network denial via `sandbox-exec` when available.
- Address-space limits are best-effort on macOS (the OS refuses some rlimits); CPU, wall-clock, file size and open-file limits still apply.
- Do not run untrusted third-party code expecting enterprise-grade isolation.

## Data
- Backups cover the SQLite database, not the original uploads in `data/uploads`. Copy that folder too for a complete backup.
- Restoring a backup replaces the live database; concurrent requests during restore are not locked out (do it while idle).
- Deleting a project cascades its learning data. There is no undo other than a backup.

## Frontend
- The UI is a desktop-first responsive web app; small screens get a drawer sidebar and the context panel hides below 1280 px.
- No i18n; English UI only.
- Markdown rendering is intentionally small (no tables in chat, no raw HTML) for safety.
