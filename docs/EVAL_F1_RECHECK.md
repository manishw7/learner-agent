# Teaching-quality evaluation · fast reasoning

- Model: `qwen3.5:9b`
- Prompt version: `eval-1`
- Modes: fast reasoning
- Cases run: 1 · skipped: 0 · passed: 1 · pass rate: 1.0
- Average live latency: 11.94 s

Checks marked *human review* are heuristic signals plus a saved transcript; they are not automated proof of teaching quality.

## By category

| Cat | Area | Cases | Passed | Avg score | Avg latency | Human review |
|---|---|---|---|---|---|---|
| F | Question-generation correctness | 1 | 1 | 1.0 | 11.94s | 1 |

## Cases

| Case | Cat | Mode | Result | Score | Latency | Detail |
|---|---|---|---|---|---|---|
| F1 | F | fast | PASS | 1.00 | 11.94s | question generation: 3 items, unique=True, answerable=True, no_leak=True |

## Response excerpts (for human review)

### F1 · Fraction diagnostic questions · fast

> {
>   "items": [
>     {
>       "question": "What is one half written as a decimal?",
>       "expected_answer": "0.5",
>       "difficulty": "easy"
>     },
>     {
>       "question": "If you have 3/4 of a pizza and eat 1/4, how much remains?",
>       "expected_answer": "2/4 or 1/2",
>       "difficulty": "easy"
>     },
>     {
>       "question": "What is the result of multiplying 1/2 by 2/3?",
>       "expected_answer": "1/3",
>       "difficulty": "easy"
>     }
>   ]
> }
