# Learning methodology

The design goal is independence, not answer delivery. Each mechanism has a job:

## Diagnostic before syllabus

A cold-start run asks written questions across the objective's prerequisites. For each item we store:

- your original answer, unchanged
- self-reported confidence
- hint level actually used
- an outcome classified by **Python**, not the model:
  - `independent`: no hint and high overlap with the expected answer
  - `with_hint`: solved after hints, or only partially
  - `unsolved`: blank, off-target or fully explained answer

Qwen writes the questions and qualitative feedback/misconceptions; it cannot upgrade your outcome. Finishing produces weaknesses and strengths used to shape the roadmap.

## Hint ladder

Every teaching/practice message carries a hint level, recorded with it:

1. **Direction** — a clue or relevant concept.
2. **Guided reasoning** — the next logical step.
3. **Simpler example** — an analogous, easier problem.
4. **Full explanation** — worked solution, followed by a fresh verification question.

Hints are not a failure; they are data. Analytics tracks hint dependence over time.

## Teaching modes

Socratic Tutor, First Principles, Active Recall, Practice, Teach Back, Exam, Simulation, Research from Library, Spaced Review. Each changes the system instruction and tool availability (Exam disables tools and hints).

## FSRS spaced repetition

Cards are scheduled with FSRS-6 (`fsrs` Python package, desired retention 0.90, no fuzzing for reproducibility). Python persists card state and the review log. The LLM never calculates a date.

Ratings: **Again** (forgot), **Hard** (recalled with effort), **Good** (recalled), **Easy** (immediate). Cards advance from learning to review, mature, and relearn after lapses.

Cards come from lessons and mistakes, not every sentence.

## Mistake memory

A mistake keeps the task, your wrong answer, confidence, reasoning, the correction, hint level, category, related concepts, a retest question and a review date. It is also written to the mistake memory layer. Pattern aggregation (category and concept counts) feeds the planner and the teacher's context.

## Practice and verification

- Numeric answers: computed and compared in Python with a tolerance.
- Code: executed against hidden assert tests in the sandbox; the pass/fail is objective.
- Open answers: graded by Qwen against a stored rubric. This is useful but fallible; the feedback and reference answer are shown so you can judge it.

Scores below 0.6 create a mistake. Scores at or above 0.8 earn XP, more when independent.

## Simulations

You get the information a decision-maker would have, then must commit to:

- what you would do and why
- the outcome you expect
- what could go wrong
- what missing information would change your mind

Only then is the outcome revealed and your decision process graded. Scenarios are labelled `fictional` or grounded in your own library (`source`); no historical outcome is invented silently.

## Analytics and honesty

Four things are displayed separately and never conflated:

| Evidence | Source |
|---|---|
| Self-reported | your confidence sliders |
| Observed | graded attempts, review counts |
| AI-estimated | model-written module mastery estimates |
| Verified | independent assessment scores |

Mastery is an estimate. Completing lessons never marks a concept mastered. Calibration compares confidence with observed success and flags overconfidence.

## Planning

The daily planner is deterministic Python. It prioritises overdue/due reviews, unresolved mistakes, the next unfinished lesson, missing diagnostics/curricula, first practice, and independent assessment when estimated mastery is high but unverified. It allocates your stated minutes greedily and explains each recommendation. Plans are recalculated when opened; the app does not pretend to work while closed.

## XP

Awarded for reviews, independent practice, simulations and corrected mistakes. Chat volume earns nothing. Streaks are encouraging, not punitive: a day is only lost when it is fully missed.
