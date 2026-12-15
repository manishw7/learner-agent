# Teaching-quality evaluation

`backend/evals/` is a rerunnable harness for checking whether the local model actually teaches, not just whether it writes fluently.

## What it records

For every case: model id, settings (mode, temperature, requested max tokens), prompt version (`eval-1`), the case, the actual response, the expected behaviour, the verdict, a score and latency. JSON results go to `backend/evals/results/`; a Markdown summary can be written with `--report`.

## Categories

| Cat | Area | Examples |
|---|---|---|
| A | Factual explanation accuracy | derivative of x², German dative article, backpropagation |
| B | Socratic questioning quality | first turn and follow-up after a learner answer |
| C | Misconception detection | wrong derivative reasoning, German `sein` auxiliary |
| D | Progressive hint quality | level 1 must not reveal; level 4 must explain and recheck |
| E | Curriculum relevance | structured roadmap for a German B1 objective |
| F | Question-generation correctness | unique, answerable items without leaking the answer |
| G | Mathematical answer verification | linear equation, arithmetic, deterministic calculation engine |
| H | Appropriate difficulty | beginner vs advanced explanation signals |
| I | Project-memory retrieval accuracy | relevant, isolated, old-important, episodic, semantic, explainability |
| J | Tool selection and calling | calculator, due reviews, next task, safety/validation harness |
| K | Independent vs hint-assisted | Python classification of outcomes |
| L | Recognising when to explain directly | repeated failed attempts |

## How judging works

- Mathematical answers and computations are checked in Python (`app.services.computation`), never by another model.
- Structured cases are validated structurally (required fields, uniqueness, no answer leakage).
- Retrieval and tool cases execute the real application code with fixed inputs.
- Qualitative cases (Socratic style, misconception feedback, difficulty) use explicit keyword/format heuristics and are flagged **human review** with the full transcript saved. They are not proof of quality by themselves.
- No unverified LLM answer is used as the only judge of correctness.

## Modes

Fast mode disables Qwen's hidden thinking; Deep enables it and gets a larger effective output budget. Deep latency is substantially higher, so by default deep runs the subset marked `deep_ok` (at least one case per category). `--deep-full` runs everything.

## Commands

```bash
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --offline
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode fast --report docs/EVALUATION_REPORT.md
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode deep --categories A,B,C,D,G,J,L
PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode both --cases A1,G1,J1
```

## Honest caveats

- A 9B model is stochastic; a single run is evidence, not a guarantee. Latency varies with machine load.
- Some checks are heuristics. Read the response excerpts for B, C, H, L before trusting a pass.
- The E2E browser suite uses a deterministic stub, not this harness; the two are complementary (UI correctness vs model quality).
- The harness does not score the frontend or the FSRS scheduler; those are covered by pytest and Playwright.
