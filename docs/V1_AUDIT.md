# V1 Audit and Stabilization Plan

Date: 2026-12-22 · Baseline commit: `5519df4` (`main`, clean tree)

## Baseline (verified, not assumed)

| Check | Result |
|---|---|
| Git | clean working tree, branch `main`, 3 prior commits |
| Backend tests | **110 passed** (`pytest`, 5.8 s) |
| Frontend build | **passes** (`tsc --noEmit && vite build`, ~12 s) |
| Browser tests | **24/24 passed** (Playwright + deterministic Ollama stub, 33 s) |
| App startup | `./start.sh` → `http://127.0.0.1:8000`, `/api/health` 200 |
| Offline behaviour | Ollama stopped: app starts, `/api/system/status` reports unreachable, no crash |
| Secrets scan | none in tracked files |
| Tracked files | 210; `data/`, `.venv`, `node_modules`, `dist` correctly ignored |
| pip dependency check | no broken requirements |
| npm audit | **2 vulnerabilities** (1 high, 1 moderate) via `react-router-dom` 6.x |

No working tree changes existed to preserve. There are no TODO/FIXME placeholders in `backend/app` or `frontend/src`.

## Architecture (as built)

- **Backend:** Python 3.15, FastAPI, raw `sqlite3` (WAL, FTS5), versioned SQL migrations (4 applied), Pydantic validation, local Ollama client, FSRS-6, typed tool registry, capability registry, sandboxed Python.
- **Frontend:** React 18, TypeScript, Vite, Tailwind, Lucide, React Router 6, local component system; no remote assets.
- **Data:** `data/learner.db`, `data/uploads/`, `data/backups/`, `data/logs/`; all ignored by git.
- **Serving:** one FastAPI process serves the API and the built SPA on `127.0.0.1:8000`.

## Findings by severity

### Critical

| ID | Finding | Evidence | Risk |
|---|---|---|---|
| C1 | Uploaded HTML/JS-capable files are served inline with their original content type from `/api/documents/{id}/file` | `backend/app/routers/reading.py` MEDIA_TYPES | A malicious uploaded HTML file could execute same-origin script and read local API data |
| C2 | Backend connectivity failure is invisible in the UI | `serverError` is stored in `AppContext` but never rendered | Users see empty states instead of "server down", and may think data was lost |
| C3 | Release metadata is stale: README calls the product a "second-iteration prototype", version is 0.1.0, no LICENSE | README line 124, package.json, no LICENSE file | Not a GitHub-ready V1; license choice belongs to the owner |

### High

| ID | Finding | Evidence | Risk |
|---|---|---|---|
| H1 | `react-router-dom` 6.x has a high-severity ReDoS advisory (GHSA-x8j4-g9rr-8j87); fix is 7.x | npm audit | Input-triggered CPU exhaustion |
| H2 | `start.sh` can silently attach to an unrelated process on port 8000; it also skips dependency refresh when manifests change | `start.sh` | Misleading "running" state or build failures |
| H3 | 30 unused TS imports/locals and 3 unused Python imports; `noUnusedLocals` is disabled | tsc `--noUnusedLocals`, AST scan | Dead code and drift |
| H4 | Missing resources surface as HTTP 400 because `NotFound` subclasses `ValueError` | `services/project.py`, `main.py` handlers | Unpredictable API semantics for clients |
| H5 | No CI; no SECURITY/CONTRIBUTING/CODE_OF_CONDUCT/CHANGELOG | repository | Regressions and unclear contribution/security process |
| H6 | Runtime and development Python dependencies are mixed (pytest is in `requirements.txt`) | `backend/requirements.txt` | Bloated runtime install |
| H7 | Small real UI bugs: book "next section" crosses chapter boundaries incorrectly; IELTS overview uses `alert()` and a hand-built DOM toast; the mock-submit URL is built with a `.replace()` hack; a misnamed icon wrapper | `BookReader.tsx`, `Ielts.tsx`, `Help.tsx` | Incorrect navigation and inconsistent UX |
| H8 | Version string is duplicated (`0.1.0`) in backend main, settings manifest, and frontend package | `main.py`, `settings.py`, `package.json` | Release metadata drift |

### Medium

| ID | Finding | Risk |
|---|---|---|
| M1 | No `.env` support even though `LEARNER_*` variables are documented; no `.env.example` | Setup friction |
| M2 | Large single-file pages (`Ielts.tsx` 635, `Mastery.tsx` 630, `types.ts` 628) | Maintainability |
| M3 | No `typecheck` npm script; tsconfig does not enforce unused symbols | Slower feedback |
| M4 | Modals have no focus trap | Accessibility gap |
| M5 | Backend dependency ranges are unpinned | Reproducibility |
| M6 | Docs contain historical iteration reports alongside current guides | Navigation clutter |
| M7 | No screenshots/demo assets in the README | Presentation only; cannot be invented |

### Low

- No LICENSE until the owner chooses one.
- No CHANGELOG.
- A local `.DS_Store` exists but is ignored.
- Mermaid bundle is large but lazily loaded.

## Features: implementation status (verified)

Fully working: multi-project workspaces; diagnostics; curriculum; teaching room with 9 modes, hints, streaming/cancellation, Fast/Deep; mastery paths; books; immersive reading; question bank; practice; FSRS review; mistakes; simulations; library ingestion/retrieval; local research/solve/visualize; skills/personas with approval; memory evidence; analytics; planner; IELTS workspace; tours; backups.

Partial by design (documented): IELTS bands are AI estimates; pronunciation is not assessed; no local speech recognition; mastery is a heuristic estimate; mock exams are practice structures; E2E AI uses a stub.

## V1 scope decision

A V1 is **the existing product, finished and trustworthy**, not a new product. Include: the three critical items, all high items, and the medium items that directly improve reliability or maintainability (M1, M3, M5, M4 if low-risk). Defer page splitting (M2) unless the main fixes leave time; it is a large mechanical change with limited user value.

## Implementation plan (each row becomes one local commit)

| # | Task | Why | Change | Files | Verification |
|---|---|---|---|---|---|
| 1 | Audit document | Establish scope | This file | `docs/V1_AUDIT.md` | reviewed |
| 2 | Safe document serving | C1 | Only PDF/audio inline; text/markdown/html as `text/plain`, unknown as attachment | `routers/reading.py`, test | new pytest asserts HTML is not served as HTML |
| 3 | Connectivity banner | C2 | Render `serverError` in the shell with a retry | `AppContext`, `AppShell` | tsc/build; manual offline check |
| 4 | Router security upgrade | H1 | Upgrade `react-router-dom` to 7.x | `package.json`, lock | npm audit, build, 24 E2E |
| 5 | Reliable start/stop | H2 | Port-ownership check, dependency freshness, clear errors, `.env` sourcing | `start.sh`, `.env.example` | start/stop on a busy port and after manifest change |
| 6 | Dead code cleanup | H3 | Remove unused imports/locals; enable `noUnusedLocals`/`noUnusedParameters`; clean Python imports | ~30 TS lines, 3 Python lines, `tsconfig.json` | tsc, pytest |
| 7 | API error semantics | H4 | 404 handler for `project.NotFound`; consistent messages | `main.py` | new pytest |
| 8 | Version centralization | H8, C3 | `APP_VERSION` in config, use everywhere, bump to 1.0.0 | `config.py`, `main.py`, `settings.py`, `package.json` | pytest, build |
| 9 | Runtime/dev dependency split | H6 | Move pytest out of runtime requirements into `requirements-dev.txt`; adjust docs/CI | requirements files, `start.sh`, docs | fresh venv install check |
| 10 | UI bug fixes | H7 | Book next-section across chapters; IELTS toast/URL cleanup; Help icon | `BookReader.tsx`, `Ielts.tsx`, `Help.tsx` | tsc, E2E |
| 11 | CI workflow | H5 | GitHub Actions: backend tests, frontend typecheck/build | `.github/workflows/ci.yml` | YAML review; commands run locally |
| 12 | Community/security docs | H5 | SECURITY, CONTRIBUTING, CODE_OF_CONDUCT, CHANGELOG | new docs | reviewed |
| 13 | README V1 polish | C3/M6 | Replace stale status, document V1 features, tests, structure, limitations; link docs | README | commands re-verified |
| 14 | Final verification | – | Full suites, build, start, offline, data check | – | report |

## V1 completion checklist

- [x] No critical or high finding left unfixed (or explicitly documented with a reason).
- [x] `pytest` passes (118 tests).
- [x] `npm run build` passes.
- [x] Playwright passes end-to-end (26 journeys, Chrome and Chromium).
- [x] `./start.sh` works on a clean state and refuses a foreign port occupant.
- [x] Offline mode behaves gracefully (Ollama stopped).
- [x] No secrets or personal data tracked.
- [x] Existing database migrated, never reset.
- [x] README/setup instructions verified.
- [x] CI workflow committed (local only; every command it runs was executed locally).
- [x] Git history clean and each commit verified.
- [ ] LICENSE pending owner choice (blocking only the public release).
