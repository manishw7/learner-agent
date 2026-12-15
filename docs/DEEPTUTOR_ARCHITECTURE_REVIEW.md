# DeepTutor architecture review

Reference: [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor), inspected at the current stable tree (README release notes: **v1.7.7**, December 2026). Licence: **Apache License 2.0**. No DeepTutor source code was copied into Learner Agent; this review records ideas and trade-offs, and every integration is an independent implementation in the existing FastAPI/SQLite/React architecture.

## 1. The most valuable DeepTutor concepts

1. **Two-level agent architecture: tools vs capabilities.** A tool is one model-selected operation; a capability owns a complete turn and may orchestrate several stages. `CapabilityManifest` declares name, description, stages, tools used, request schema and config defaults (`deeptutor/core/capability_protocol.py`).
2. **Mastery Path as a knowledge graph.** Modules contain knowledge points with types (memory/concept/procedure/design), prerequisite ids, module pass thresholds, and a deterministic mastery gate separated from the model that teaches (`deeptutor/learning/`).
3. **Evidence-driven mastery with provenance.** Attempts, qualitative assessments, hints used, confidence and learner overrides produce a mastery score (recency-weighted accuracy with a low-confidence cap) and a status ladder (`not_yet_covered` → `partially_explained` → `practiced_with_help` → `independently_demonstrated`), while the UI distinguishes AI estimates from independent demonstration.
4. **Modes inside one capability.** Mastery has outline, study and review modes; the model teaches but the gate that permits advancement is an engine call.
5. **Block-based living books.** Books are structured into chapters, sections and typed blocks (text, callout, quiz, figure, code, timeline, flashcards, diagnostic, pretest, retrieval practice, module test, progress dashboard) with statuses and incremental generation (`deeptutor/book/`).
6. **Immersive Reading as the ordinary agent loop bound to open material.** The document is bound server-side; a locate pre-pass and reading tools ground answers; the source stays visible for verification.
7. **Question Bank as a graded-question store, distinct from notes.** One tool with six actions (overview, list, organize, unfile, bookmark, record) over entries that carry correct answers and categories.
8. **Skills as on-demand Markdown packages** (`SKILL.md`) plus **personas** (`PERSONA.md`) as behaviour/voice presets, loaded into a turn rather than hard-coded.
9. **Structured, safe visuals.** The visualize agent returns a render type (mermaid, chart, etc.) and data that the frontend renders, instead of executing generated HTML/JS.
10. **Research pipeline with traceable sources**, and **Solve as a plan/step gate with bounded replanning** rather than one-shot answer generation.
11. **Capability-scoped tool mounting.** Only the tools a capability needs are mounted, with per-turn event streams and stage events.

## 2. Which concepts are already present in Learner Agent

| DeepTutor concept | Learner Agent equivalent |
|---|---|
| Tool registry with validated schemas | `backend/app/tools/` (20 typed tools, permissions, logging, duplicate protection) |
| Capability-selected turns | Teaching modes + dedicated routers (partial; no first-class capability object) |
| Mastery gate separate from the model | Diagnostic outcomes classified in Python; module mastery estimates; FSRS scheduling |
| Evidence and review scheduling | FSRS-6 review log, mistake journal, attempts, XP, analytics |
| Knowledge library retrieval | Documents/chunks with page citations, FTS5 + EmbeddingGemma hybrid retrieval |
| Book-like study material | Curriculum lessons (Markdown), not a structured book engine |
| Immersive reading | Knowledge viewer with chunks and page refs, but no split reading/tutor experience |
| Question bank | Exercise/attempt history and flashcards, but no unified question store |
| Skills/personas | Nine built-in teaching modes; not user-editable skills |
| Memory levels and inspection | Six memory layers, Memory page, retrieval explain inspector |
| Research over local material | Library search + teaching tools, no multi-stage research workflow |
| Solve workflow | Practice/Socratic modes, no plan-step-gate solver |
| Structured visuals | Markdown only |
| Streaming with cancellation | SSE teaching stream with cancellation-safe persistence |

## 3. Which are missing

- A first-class capability registry with manifests, stages, permissions and persisted runs.
- Mastery Path persistence, dependency graph, node workspace and evidence-derived status.
- Book engine with chapters/sections, citations, progress and section-level regeneration.
- Split-screen immersive reading with selection-aware Little Tutor and saved highlights.
- A unified Question Bank with deduplication and routing into practice/quiz/exam/recall/review.
- Structured visualization capability and renderer.
- Multi-stage local research reports with citation traceability.
- A solve workflow with explicit plan/steps/verification/follow-up.
- User-editable skills/personas loaded safely from local Markdown.
- Memory evidence navigation from a memory to its supporting attempt/session/lesson.
- A complete IELTS Academic template (workspace, mastery path blueprint, writing bands, reading/listening items, speaking limitation, revisions, weekly plan).
- Guided in-app tours and a first-run onboarding choice.

## 4. Which should be incorporated

1. **Capability registry** (lightweight, in-process): manifests with input/output schemas, required context, tools, stages, persistence, permissions, reasoning requirement. Executed by the existing orchestrator; runs persisted in SQLite.
2. **Mastery Path**: knowledge points with prerequisites, evidence, status, FSRS-linked reviews and a graph UI. This is the central new learning surface.
3. **Book engine**, scoped to the local library: outline → chapters → sections generated incrementally with citations; reader with chapter chat and saved notes.
4. **Immersive reading + Little Tutor**: split view, highlights, selection-scoped tutor session that inherits document/page/project.
5. **Question Bank**: one store for complex questions distinct from flashcards, with dedupe and routing.
6. **Visualize / Solve / Local Research** as three new capabilities with structured, safely rendered outputs.
7. **Skills/personas**: local Markdown files, explicit approval, no auto-download.
8. **Memory evidence inspector** on the existing memory tables, not a second memory system.
9. **IELTS Academic template** as a first-class framework on top of mastery paths, question bank, assessments and planner.
10. **Guided tours** and in-app help rendering the written guides.

## 5. Which are inappropriate for this project's architecture

| DeepTutor element | Why not here |
|---|---|
| Multi-user accounts, workspaces, guardians, partner channels | Learner Agent is a single-user loopback app with no hosted auth. |
| Durable turn store with event replay, worker leases, path leases | Designed for concurrent multi-client replay; the local app persists completed and partial messages directly. |
| Provider failover, model registries for many vendors | Only local Ollama is allowed; no cloud provider may be selected. |
| Web search, remote MCP, cloud speech providers | Explicitly excluded from the default experience. |
| Next.js server components, WebSocket transport, plugin worker processes | The stack is FastAPI + static React with SSE; replacing it would be a rewrite, not an enhancement. |
| DeepTutor's own spaced-repetition scheduler | Learner Agent already has FSRS-6 with a review log; duplicating it would create two sources of truth. |
| Its own mastery storage/JSON models and migration system | Learner Agent has a versioned SQLite migration system; new tables extend it. |
| Packaged module wheels and the EduHub skill marketplace | Unnecessary dependency surface; skills stay local and explicitly approved. |
| PDF/EPUB rendering pipeline with interactive HTML blocks | We can ship Markdown/PDF reading and structured safe visuals without an HTML execution surface. |

## 6. Technical trade-offs of each proposed integration

| Integration | Benefit | Cost / risk | Decision |
|---|---|---|---|
| Capability registry | One place to describe workflows, permissions, stages and persistence; enables capability history and tests | Another indirection layer over existing services; manifests can drift from implementations | Implement thin: manifests reference real service functions, and every capability has a test |
| Mastery Path | Non-linear learning, prerequisite awareness, evidence-based status, connects diagnostics, practice, FSRS and mistakes | Schema and UI complexity; LLM-generated graphs may be wrong; mastery scoring can be gamed by one lucky answer | Implement with editable graph, recency-weighted capped score, separate verified flag and FSRS-linked reviews |
| Book engine | Structured study material from the learner's own library with citations | Generation cost and context limits; citation hallucination risk | Incremental section generation, per-section retrieval, citations stored with page refs, editable sections, explicit "AI explanation" markers |
| Immersive reading | Keeps the source visible while tutoring a selection | Requires reading-session state and a UI redesign of the library | Implement with stored highlights and a tutor session bound to document/page/selection |
| Question Bank | A durable store for complex questions distinct from cards | Duplication with exercises/attempts; sync complexity | Implement with content-based dedupe and links to source lesson/mistake; route into existing practice and FSRS |
| Visualize | Safe diagram output improves explanations | Renderer dependency; Mermaid can render complex input | Allow-list spec types; frontend renders with Mermaid strict security and our own table/timeline/chart components; never execute HTML |
| Local research | Structured reports over the learner's library | Multi-call latency; citation accuracy | Decompose → retrieve per sub-question → synthesize with numbered source excerpts; Python validates every citation id |
| Solve | Explicit reasoning structure and verification | Overlap with teaching/practice | Implement as a capability that composes existing practice/teaching primitives and Python verification |
| Skills/personas | User-extensible teaching behaviour | Prompt injection from imported files | Local Markdown only; unapproved skills are never loaded; explicit approval UI |
| Memory evidence inspector | Trust and debuggability | Requires joining many tables | Add evidence links from meta/source ids; no new memory store |
| IELTS template | Demonstrates the framework and is a real need | Enormous scope; risk of fake official scoring | Implement the core loop with explicit AI-estimated bands, criterion evidence, no official claims, text-only speaking limitation |
| Guided tours | Onboarding without static docs | Fragile selectors when UI changes | Data-driven tour steps keyed to stable `data-tour` attributes |

## Reference facts recorded for reproducibility

- Repository inspected at the current stable tree; README release notes name v1.7.7 (2026-12-12).
- Licence: Apache-2.0 (`LICENSE`). Third-party notices exist in `THIRD_PARTY_NOTICES.md`.
- Relevant source areas: `deeptutor/capabilities/`, `deeptutor/learning/`, `deeptutor/book/`, `deeptutor/reading/`, `deeptutor/tools/question_bank.py`, `deeptutor/services/skill/`, `deeptutor/services/persona/`, `deeptutor/agents/visualize/`, `deeptutor/agents/research/`, `deeptutor/capabilities/solve/`.
