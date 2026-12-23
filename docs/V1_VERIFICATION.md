# V1 Verification Report

Date: 2026-12-22 · Branch `main` · Verified version **1.0.0**

## Environment

| Item | Value |
|---|---|
| Hardware | MacBook Pro, Apple M1 Pro, 16 GB unified memory |
| OS | macOS |
| Python | 3.15 (local venv), 3.12 (CI-target venv, verified on this machine) |
| Node / npm | 26 / current |
| Browsers | Google Chrome (default E2E), Playwright Chromium (CI path) |
| Local models | Ollama; Qwen 3.5 9B and EmbeddingGemma (AI features only) |

## Results

| Check | Command | Result |
|---|---|---|
| Backend tests (local) | `cd backend && ../.venv/bin/python -m pytest -q` | **118 passed** |
| Backend tests (CI Python) | Python 3.12 venv + `requirements-dev.txt` → `pytest` | **118 passed** |
| Frontend typecheck | `cd frontend && npm run typecheck` | **passed** |
| Frontend production build | `cd frontend && npm run build` | **passed** (~12 s) |
| Browser journeys (Chrome) | `cd frontend && npx playwright test` | **26/26 passed** |
| Browser journeys (Chromium, CI path) | `PW_CHANNEL=chromium npx playwright test` | **26/26 passed** |
| Application start | `./start.sh` | **passed**; `/api/health` 200, UI served |
| Port-conflict safety | dummy server on :8000 then `./start.sh` | **refused with exit 1**, clear message |
| `.env` support | temporary `.env` with a custom Ollama URL → restart | **passed**; URL applied; removed afterwards |
| Dependency refresh | `touch frontend/package-lock.json` → `./start.sh` | **passed**; reinstall triggered |
| Offline behaviour | Ollama stopped → `./start.sh` + pages | **passed**; app runs, reports offline, no crash |
| Runtime Python install | fresh venv → `pip install -r backend/requirements.txt` | **passed**; imports OK |
| Dev Python install | fresh venv → `pip install -r backend/requirements-dev.txt` | **passed**; pytest available |
| Dependency health | `pip check` / `npm audit --omit=dev` | **clean** / **0 vulnerabilities** |
| Secrets in tracked files | pattern scan of `git ls-files` content | **none found** |
| Private/generated files tracked | `git ls-files` filter for data/db/env/node_modules/dist | **none** |
| Existing database | `PRAGMA user_version; SELECT COUNT(*) FROM projects` | **version 4, projects 0**, unchanged |

## Coverage of the V1 checklist

See `docs/V1_AUDIT.md`. Every checklist item is verified. The project owner selected the **MIT License** after the audit, and `LICENSE` plus `THIRD_PARTY_NOTICES.md` were added.

## What could not be verified here

- **GitHub Actions itself**: the workflow was written and every command it runs was executed locally (backend on 3.12, Chromium E2E, build), but GitHub's runner environment cannot be executed from this machine.
- **Physical internet disconnection**: privacy is verified by a runtime request audit (all requests to `127.0.0.1`) and an offline-Ollama run, not by pulling a network cable.
- **Real speech recognition/pronunciation**: no local speech model is configured; the app states this limitation.
- **Real IELTS examiner scoring**: by definition not available; bands are AI estimates.

## Remaining problems

- No blocking repository-readiness problem remains; the MIT license is in place.
- Large page components (`Ielts.tsx`, `Mastery.tsx`) remain cohesive but large; splitting them is recorded as future maintainability work.
- Major frontend upgrades (React 19, Tailwind 4, Vite 8, TypeScript 7) are intentionally deferred; the current stack is supported and vulnerability-free.
- A restore during concurrent requests is not locked out; do restores while idle (documented).

## Honest status

This is a **verified working V1 for local, single-user use**, not a production multi-user service. It has no authentication by design and must remain bound to `127.0.0.1`.
