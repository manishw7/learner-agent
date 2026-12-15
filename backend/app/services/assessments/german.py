"""German language assessment with CEFR metadata."""
from __future__ import annotations

from .base import AssessmentSpec, Criterion

CEFR_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]

SPEC = AssessmentSpec(
    key="german",
    label="German (CEFR-based)",
    description="Communicative German feedback organised by CEFR descriptors.",
    criteria=[
        Criterion("accuracy", "Grammatical accuracy", "Case, gender, verb position and conjugation."),
        Criterion("range", "Range", "Vocabulary and structures appropriate to the CEFR level."),
        Criterion("fluency", "Fluency", "Natural flow and self-correction."),
        Criterion("task", "Communicative task", "Does it actually accomplish the real-world goal?"),
    ],
    verifier="rubric",
    official=False,
    disclaimer="CEFR band estimates are AI-estimated practice feedback, not an official language certificate.",
    levels=CEFR_LEVELS,
)


def normalize_level(level: str | None) -> str:
    if not level:
        return "A1"
    cleaned = level.strip().upper()
    return cleaned if cleaned in CEFR_LEVELS else "A1"
