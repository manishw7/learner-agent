"""Machine-learning conceptual assessment."""
from __future__ import annotations

from .base import AssessmentSpec, Criterion

SPEC = AssessmentSpec(
    key="machine_learning",
    label="Machine Learning",
    description="Conceptual and practical ML feedback with explicit limitations.",
    criteria=[
        Criterion("correctness", "Technical correctness", "Definitions and mechanisms are accurate."),
        Criterion("mechanism", "Mechanism", "Explains why it works, not only what it is called."),
        Criterion("application", "Application", "Connects the idea to a concrete example or failure mode."),
        Criterion("limits", "Limitations", "Knows when the method breaks or is misapplied."),
    ],
    verifier="rubric",
    official=False,
    disclaimer="AI-estimated conceptual feedback; implementation claims should be checked by running code.",
)
