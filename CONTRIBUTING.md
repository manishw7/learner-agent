# Contributing

Thanks for considering a contribution. Learner Agent is a local-first learning
app; contributions must preserve that.

## Setup

```bash
./start.sh                       # installs runtime deps, builds the UI, starts the app
./.venv/bin/pip install -r backend/requirements-dev.txt
cd frontend && npx playwright install chromium   # for browser tests
```

## Architecture in one minute

- `backend/app/routers/` – HTTP endpoints by domain.
- `backend/app/services/` – business logic: teaching, memory, mastery, books,
  question bank, IELTS, capabilities, FSRS wrappers, sandbox.
- `backend/app/tools/` – typed tools the local model may request.
- `backend/app/migrations/` – append-only SQL migrations.
- `frontend/src/` – React/TypeScript UI.
- `backend/tests/`, `frontend/e2e/`, `backend/evals/` – test layers.

See `docs/ARCHITECTURE.md` for the full picture.

## Before opening a pull request

1. Never commit `data/`, `.env`, model files, build output or personal material.
2. Add a new migration instead of editing an applied one.
3. Keep the app loopback-only. Do not add cloud inference, telemetry, remote
   assets or an auth dependency without prior discussion.
4. Run:
   ```bash
   cd backend && ../.venv/bin/python -m pytest -q
   cd frontend && npm run build && npx playwright test
   ```
5. Add tests for behaviour changes. Do not weaken or delete failing tests.
6. Use Conventional Commits (`fix:`, `feat:`, `refactor:`, `docs:`, `test:`,
   `chore:`, `ci:`). One logical change per commit.

## Code style

- Python: typed, explicit SQL, no unnecessary dependencies; keep deterministic
  logic out of prompts.
- TypeScript: strict mode with unused-symbol checks; prefer the existing UI
  primitives over new libraries.
- Errors: user-visible messages must be actionable; never swallow a failure
  silently.
- AI output is untrusted: validate structure and permissions in Python.

## Security

Read `SECURITY.md` before touching uploads, backups, the sandbox or tool
execution. Report vulnerabilities privately, not in a public issue.

## License

The project is MIT-licensed (see `LICENSE`). By contributing you agree that
your contribution is provided under the same MIT License. Third-party
materials and model weights keep their own terms (`THIRD_PARTY_NOTICES.md`).
