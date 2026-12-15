"""Structured problem solving with Python verification.

The model reasons; Python checks any numeric claim it can and appends an
independent follow-up problem. Nothing is revealed prematurely because the
whole workflow is an explicit request, not a practice hint.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from . import computation, llm, memory, project, retrieval

SOLVE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "understanding": {"type": "string"},
        "knowns": {"type": "array", "items": {"type": "string"}},
        "unknowns": {"type": "array", "items": {"type": "string"}},
        "plan": {"type": "array", "items": {"type": "string"}},
        "steps": {"type": "array", "items": {"type": "string"}},
        "final_answer": {"type": "string"},
        "verification_expression": {"type": "string"},
        "follow_up_problem": {"type": "string"},
        "follow_up_answer": {"type": "string"},
    },
    "required": [
        "understanding", "knowns", "unknowns", "plan", "steps",
        "final_answer", "verification_expression", "follow_up_problem", "follow_up_answer",
    ],
}

SOLVE_SYSTEM = (
    "You solve problems as a rigorous tutor. Separate what is given from what must be found, "
    "commit to a plan, execute it in steps, and verify. Never skip verification when a calculation "
    "is checkable. Do not reveal a practice answer before the learner attempts it; this is an "
    "explicit solve request, so a full solution is expected. Return only the requested JSON."
)


def solve(conn: sqlite3.Connection, project_id: int, problem: str, reasoning: str | None = None) -> dict[str, Any]:
    problem = (problem or "").strip()
    if len(problem) < 3:
        raise ValueError("Describe the problem first")
    proj = project.get_project(conn, project_id)
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=problem, limit=5)
    library_context = retrieval.context_for_prompt(conn, project_id=project_id, query=problem, limit=3, max_chars=2500)
    prompt = "\n\n".join(part for part in [
        project.snapshot_for_prompt(conn, project_id),
        memory_context,
        library_context,
        f"Problem:\n{problem}",
        "Steps: each string is 'short title :: the actual work and reasoning'. Include units and intermediate results.",
        "verification_expression: pure arithmetic that evaluates to the final numeric answer itself "
        "(for x = 6 from 2x + 5 = 17, write '(17-5)/2'). No '=' sign and no comparison operators. "
        "Use an empty string if the answer is not numeric. final_answer must contain the number if numeric.",
        "Then write one independent follow-up problem of the same kind and its answer.",
        f"Learner language hint: {proj['name']}.",
        "Return JSON matching the schema.",
    ] if part)
    data = llm.chat_json(
        conn, prompt, system=SOLVE_SYSTEM, schema=SOLVE_SCHEMA,
        temperature=0.3, num_predict=3500, reasoning=reasoning,
    )
    steps = []
    for raw in (data.get("steps") or [])[:12]:
        text = str(raw)
        title, _, work = text.partition("::")
        steps.append({"title": title.strip()[:200] or "Step", "work": (work or text).strip()[:4000]})
    verification: dict[str, Any] = {"status": "not_applicable"}
    expression = str(data.get("verification_expression") or "").strip()
    expected = computation.extract_number(str(data.get("final_answer") or ""))
    if expression and "==" in expression:
        # The model sometimes supplies an equation despite the contract.
        # Evaluate both sides and report whether it actually checks the answer.
        left, _, right = expression.partition("==")
        try:
            left_value = computation.calculate(left.strip())["value"]
            right_value = computation.calculate(right.strip())["value"]
            equation_holds = abs(float(left_value) - float(right_value)) <= 0.01
            matches_answer = expected is not None and (
                abs(float(left_value) - expected) <= 0.01 or abs(float(right_value) - expected) <= 0.01
            )
            verification = {
                "status": "verified" if equation_holds and matches_answer else "mismatch",
                "expression": expression,
                "left": left_value, "right": right_value, "claimed": expected,
                "equation_holds": equation_holds,
                "note": "Comparison expressions are accepted for diagnosis, but the contract is a pure arithmetic expression.",
            }
        except computation.CalculationError as exc:
            verification = {"status": "unverifiable", "expression": expression, "error": str(exc)}
    elif expression:
        try:
            computed = computation.calculate(expression)
            if expected is None:
                verification = {"status": "computed", "expression": expression, "value": computed["value"]}
            else:
                matches = abs(float(computed["value"]) - expected) <= max(0.01, abs(expected) * 0.001)
                verification = {
                    "status": "verified" if matches else "mismatch",
                    "expression": expression,
                    "value": computed["value"],
                    "claimed": expected,
                }
        except computation.CalculationError as exc:
            verification = {"status": "unverifiable", "expression": expression, "error": str(exc)}
    return {
        "understanding": str(data.get("understanding") or "")[:2000],
        "knowns": [str(item)[:300] for item in (data.get("knowns") or [])][:12],
        "unknowns": [str(item)[:300] for item in (data.get("unknowns") or [])][:12],
        "plan": [str(item)[:400] for item in (data.get("plan") or [])][:10],
        "steps": steps,
        "final_answer": str(data.get("final_answer") or "")[:4000],
        "verification": verification,
        "follow_up_problem": str(data.get("follow_up_problem") or "")[:2000],
        "follow_up_answer": str(data.get("follow_up_answer") or "")[:2000],
        "note": "Verification is Python arithmetic. A mismatch means the model's final answer is suspect.",
    }
