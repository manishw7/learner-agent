# Known limitations

Honest list after the second iteration.

## Platform and deployment
- Single-user app with **no authentication**. It must stay bound to `127.0.0.1`; do not expose it to a network.
- macOS is the primary target. On other platforms the sandbox reports `isolation: limited` and model-generated Python execution is disabled (user-initiated code exercises still run with resource limits only).
- No mobile app and no multi-device sync. Backups are manual files.

## AI behaviour
- Open-ended answers are graded by a 9B local model against a rubric. It can be inconsistent; numeric and code answers are verified deterministically.
- The model makes real mistakes. The evaluation harness caught an incorrect German claim ("Ich habe nach Berlin gegangen" declared correct). Treat confident prose as checkable, not authoritative.
- Deep reasoning mode is much slower (observed average ~26 s vs ~9 s in Fast across the eval subset) and hidden reasoning consumes output budget. The app expands the budget and never persists an empty visible answer, but very hard prompts can still end in a fallback message.
- Teaching replies are streamed. Cancellation persists the partial answer exactly once, but the worker may take a moment (until the next token) to stop the underlying generation.
- Tool calling is bounded and validated, but a 9B model can still pick a wrong tool or malformed arguments. Errors are returned to the model and logged.
- AI-heavy actions can take minutes on a 16 GB M1 Pro; there is no queue UI beyond loading states.

## Knowledge library
- No OCR: scanned/image-only PDFs yield little or no text.
- No EPUB, audio or video ingestion.
- Embeddings are optional. When the embedding model is unavailable, documents are `text_only` (keyword search) and say so. Every extracted chunk is kept; there is no silent 400-chunk truncation.
- Changing the embedding model makes older vectors incomparable; they are ignored until you re-index.
- Re-indexing a large document competes with tutoring only in a soft, bounded way (`activity.py`).

## Learning features
- Mastery estimates are model-written or heuristic, not validated measurement. Only independent assessment scores are labelled verified.
- IELTS/GRE/German modules are assessment *frameworks* with rubrics and validators, not official exam emulators or certificates. IELTS feedback is explicitly AI-estimated, never an official examiner score.
- Anki export is TSV (front, back, tags), not `.apkg`.
- IELTS speaking and German dialogue are text-only: no speech recognition or synthesis.
- Simulations are one scenario at a time with a single graded decision; no branching aftermath.
- Language-level feasibility uses a rough CEFR hour reference; other domains only report available hours.

## Python sandbox
- Defence in depth, not a certified security boundary. macOS Seatbelt is deprecated by Apple.
- The profile denies personal home directories, shared temp folders and volumes except the run workdir, and denies network. Canaries verify this, but no sandbox is perfect.
- Child processes are not forbidden outright; any spawned process inherits the same sandbox.
- Memory limits are best-effort on macOS (an RSS watchdog plus rlimits), not a hard kernel guarantee.

## Data
- Complete backups include the database and uploaded documents, but not the virtualenv, frontend build or model weights (reproducible).
- Restore replaces the live database and uploads; concurrent requests are not locked out. Do it while idle.
- Deleting a project cascades its learning data. Only backups provide an undo.

## Frontend and testing
- The Playwright suite runs against a deterministic Ollama stub, so it proves UI/orchestration behaviour, not model quality. Model quality is covered separately by `backend/evals`.
- No i18n (English UI only).
- The accessibility snapshot region of the in-app browser used during development did not expose some main content; automated checks rely on Playwright instead.


## Third-iteration limits
- Mastery estimates are simple recency-weighted accuracy with a confidence cap; they are not psychometric measurement. Verified means one independent assessment passed.
- Book sections can be generated with zero validated citations; the app says so rather than inventing them. Long books are generated one section at a time.
- IELTS bands are local-model estimates from criteria. They can be harsh or generous (a live run gave very low bands to a short, repetitive essay). The evidence is shown so you can judge it. No official score exists.
- IELTS speaking pronunciation is never assessed; no local speech model is configured. Audio can be stored and played, but not transcribed.
- IELTS Task 1 images are text prompts only; there is no vision model.
- The IELTS mock is a timed practice structure; it does not produce a four-skill official-style band.
- The generic exam capability grades answers through the Question Bank; reading-accuracy style results are not bands.
- Mermaid is a large lazy-loaded dependency; the Visualize page is heavier than the rest of the app.
- Guided tours highlight real UI but are not a fully interactive sandbox: some steps explain while others navigate.
- The Ollama stub used by Playwright verifies UI/orchestration, not model quality.
