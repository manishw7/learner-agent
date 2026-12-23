# Third-party notices

Learner Agent's original source code is licensed under the MIT License (see
`LICENSE`). That license covers **only** the original code in this repository.
It does not cover third-party libraries, platform components, model weights or
materials supplied by the user.

This list covers direct dependencies and important platform/model components.
The complete transitive dependency graph is recorded in `frontend/package-lock.json`
and `backend/requirements*.txt`; every package keeps its own upstream license
and copyright, and the authoritative text ships with each installed package.

## Frontend runtime dependencies

| Package | Version (verified) | License | Project |
|---|---|---|---|
| react | 18.3.1 | MIT | Meta / React contributors |
| react-dom | 18.3.1 | MIT | Meta / React contributors |
| react-router-dom | 7.18.8 | MIT | Remix Software |
| lucide-react | 0.468.0 | ISC | Lucide contributors |
| mermaid | 12.4.1 | MIT | Mermaid contributors |
| clsx | 2.1.1 | MIT | Luke Edwards |
| tailwind-merge | 2.6.2 | MIT | tailwind-merge contributors |

## Frontend development dependencies

| Package | Version (verified) | License |
|---|---|---|
| @playwright/test | 1.66.0 | Apache-2.0 |
| @types/react, @types/react-dom | 18.x | MIT |
| @vitejs/plugin-react | 4.7.0 | MIT |
| autoprefixer | 10.7.1 | MIT |
| postcss | 8.5.35 | MIT |
| tailwindcss | 3.4.19 | MIT |
| typescript | 5.9.3 | Apache-2.0 |
| vite | 6.4.6 | MIT |

## Backend runtime dependencies

| Package | Version (verified) | License |
|---|---|---|
| fastapi | 0.168.1 | MIT |
| uvicorn | 0.57.0 | BSD-3-Clause |
| pydantic | 2.14.4 | MIT |
| httpx | 0.29.0 | BSD-3-Clause |
| pypdf | 7.4.0 | BSD-3-Clause |
| python-docx | 1.2.0 | MIT |
| python-pptx | 1.0.2 | MIT |
| python-multipart | 0.0.34 | Apache-2.0 |
| fsrs | 6.3.4 | MIT |

## Backend development dependencies

| Package | Version (verified) | License |
|---|---|---|
| pytest | 9.2.0 | MIT |

## Platform components

- **SQLite** (embedded via Python's `sqlite3`) is in the public domain.
- **Python** is distributed under the Python Software Foundation License.
- Browser and operating-system components are not distributed with this project.

## Language and embedding models (NOT bundled, NOT covered by MIT)

Learner Agent never includes model weights in this repository. Models are
downloaded separately by the user through [Ollama](https://ollama.com), and
their own terms apply:

- **Qwen 3.5 9B** (`qwen3.5:9b`) - published by the Qwen team. The local Ollama
  model metadata reports the **Apache License 2.0**. Verify the model card of
  the exact release you install.
- **EmbeddingGemma** (`embeddinggemma:latest`) - published by Google. The local
  Ollama model metadata reports the **Gemma Terms of Use**, which is a
  custom license, not an OSI open-source license. Review it before commercial
  use or redistribution; it is not redistributed here.

Downloading a model means accepting its publisher's terms. MIT licensing of
this application's code does not relicense any model.

## User-provided materials

Documents, notes, audio, transcripts and other material you import remain
yours. They are stored locally under `data/` (git-ignored) and are never
included in this repository or uploaded by the application.

## Bundled assets

- `frontend/public/favicon.svg` is an original Learner Agent asset.
- The UI uses system fonts only; no third-party fonts are bundled.
- `backend/tests/fixtures/sample.pdf` is a locally generated test fixture, not
  third-party material.
- No stock images, icon packs beyond Lucide, or third-party audio are bundled.

## Architectural reference (no code copied)

The capability/mastery architecture was informed by studying
[HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor), which is licensed under
Apache-2.0. No DeepTutor source code is included in this repository; the
review is documented in `docs/DEEPTUTOR_ARCHITECTURE_REVIEW.md`.

## License review conclusion

All direct code dependencies use permissive licenses (MIT, ISC, BSD-3-Clause,
Apache-2.0) that are compatible with distributing this application under MIT.
The Gemma Terms of Use apply only to the separately downloaded embedding model,
not to this repository's code. No material incompatibility was found for
publishing the code and documentation.
