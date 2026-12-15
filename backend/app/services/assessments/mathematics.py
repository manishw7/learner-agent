"""Mathematics assessment: exact verification plus reasoning criteria."""
from __future__ import annotations

from .base import AssessmentSpec, Criterion

SPEC = AssessmentSpec(
    key="mathematics",
    label="Mathematics",
    description="Exact final-answer verification in Python, with reasoning feedback.",
    criteria=[
        Criterion("answer", "Correct final answer", "Exact value within tolerance."),
        Criterion("method", "Valid method", "The steps follow from the problem, not from guessing."),
        Criterion("communication", "Clear derivation", "Work is readable and conclusions are stated."),
    ],
    verifier="numeric",
    official=False,
    disclaimer="Numeric checking is exact; reasoning feedback is AI-estimated.",
)
