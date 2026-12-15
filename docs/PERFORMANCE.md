# Measured performance

All numbers were measured on this machine: MacBook Pro, Apple M1 Pro, 16 GB unified memory, macOS, Ollama. They are single observations, not benchmarks or guarantees. Latency depends on model load state and what else is running.

## Local models

| Model | Role | On-disk size |
|---|---|---|
| `qwen3.5:9b` | reasoning, teaching, planning | 6.55 GB |
| `embeddinggemma:latest` | embeddings | 0.62 GB |

Embeddings are 768-dimensional.

## Model latency (teaching-quality evaluation run)

Wall-clock average over the recorded evaluation run (`docs/EVALUATION_REPORT.md`):

| Mode | Cases | Average live latency | Pass rate |
|---|---|---|---|
| Fast (hidden thinking disabled) | 24 | **8.2 s** | 83.3% |
| Deep (hidden thinking enabled, expanded budget) | 17 (subset) | **43.5 s** | 88.2% |

Slowest Deep case: ~77 s. Deep mode improves some reasoning cases but costs roughly five times the latency in this run. The two pass rates are not directly comparable because Deep runs a subset.

Earlier observations: a full 5-module curriculum took 266.8 s with thinking enabled; after disabling thinking, diagnostic question generation took 10 s, feedback 5 s, exercise generation 11 s, simulation generation 23 s, and a tool-calling round trip 4 s.

## Document ingestion

A 5.5 MB plain-text document produced **9,000 chunks**. All 9,000 were embedded and stored (the former 400-chunk cap is gone), taking **8.28 s** with the deterministic stub embedding server, not the real EmbeddingGemma model. Server RSS grew from **72 MB to 127 MB**. No errors were logged. With the real embedding model this takes longer; progress is persisted and visible, and indexing is retried on demand.

## API and concurrency

Average of five requests each against the running server:

| Endpoint | Average |
|---|---|
| `GET /api/projects` | 5.6 ms |
| `GET /api/projects/{id}/context` | 7.9 ms |
| `GET /api/dashboard` | 7.3 ms |
| `GET /api/projects/{id}/analytics` | 7.7 ms |
| `GET /api/search?q=memory` | 10.5 ms |

Ten concurrent context requests completed in **90 ms** wall clock (SQLite WAL, threadpool).

## Test suite timings

- Backend: 110 tests in ~5 s (offline, deterministic).
- Browser: 24 Playwright journeys in ~30 s (deterministic Ollama stub, disposable database).
- Frontend bundle: ~430 KB JavaScript (119 KB gzip), ~32 KB CSS (6.3 KB gzip). Mermaid is lazy-loaded only by the Visualize page (~0.7 MB + ELK ~1.5 MB uncompressed), which is the largest frontend cost and never loads on other pages.

## Resource behaviour

- One model server (Ollama) and one app process; no Docker, Redis or vector database.
- Background indexing yields to active tutoring between embedding batches (`services/activity.py`).
- The Python sandbox is bounded by timeout, CPU/file limits, an RSS watchdog and capped output.
- No out-of-memory failure was observed during development. Memory use during real model inference is dominated by Ollama and was not profiled in depth.
