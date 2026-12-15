"""GRE assessment helpers.

Quantitative items must be numerically verifiable; a generated question with
no deterministic expected value is flagged instead of trusted.
"""
from __future__ import annotations

from typing import Any

from .base import AssessmentSpec, Criterion

SPEC = AssessmentSpec(
    key="gre",
    label="GRE preparation",
    description="Quantitative reasoning with exact numeric validation, verbal reasoning with rubric feedback.",
    criteria=[
        Criterion("answer", "Correct final answer", "The selected or computed answer is correct."),
        Criterion("reasoning", "Valid reasoning", "The method generalises and is not a lucky shortcut."),
        Criterion("timing", "Timing awareness", "Efficient under exam conditions."),
    ],
    verifier="numeric",
    official=False,
    disclaimer="AI-generated GRE-style questions are practice material, not official ETS questions.",
)


def validate_quant_item(expected: Any, options: list[str] | None = None) -> dict[str, Any]:
    """Flag poorly calibrated quantitative items before they reach the learner."""
    try:
        value = float(expected)
    except (TypeError, ValueError):
        return {"valid": False, "reason": "Quantitative items need a numeric expected answer."}
    if not value == value or value in (float("inf"), float("-inf")):
        return {"valid": False, "reason": "Expected answer is not finite."}
    if options is not None:
        if len(options) < 2:
            return {"valid": False, "reason": "Multiple-choice items need at least two options."}
        import re

        def number(option: str) -> float | None:
            match = re.search(r"-?\d+(?:\.\d+)?", option.replace(",", ""))
            return float(match.group()) if match else None

        numbers = [number(option) for option in options]
        if not any(candidate is not None and abs(candidate - value) < 1e-6 for candidate in numbers):
            return {"valid": False, "reason": "No option matches the computed answer."}
    return {"valid": True, "value": value}
