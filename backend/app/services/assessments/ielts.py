"""IELTS Academic assessment descriptors.

Feedback is AI-estimated and must never be presented as an official IELTS
examiner band score.
"""
from __future__ import annotations

from .base import AssessmentSpec, Criterion

SPEC = AssessmentSpec(
    key="ielts",
    label="IELTS Academic (AI-estimated feedback)",
    description="Four-criterion feedback for IELTS writing and speaking tasks.",
    criteria=[
        Criterion("task_response", "Task Response / Achievement", "Addresses every part of the task with a clear position."),
        Criterion("coherence", "Coherence & Cohesion", "Logical organisation, paragraphing and linking."),
        Criterion("lexical", "Lexical Resource", "Range, precision and natural collocation."),
        Criterion("grammar", "Grammatical Range & Accuracy", "Variety of structures with few errors."),
        Criterion("fluency", "Fluency (speaking)", "Flow, pace and coherence of spoken answers.", 0.8),
    ],
    verifier="rubric",
    official=False,
    disclaimer=(
        "This is AI-estimated feedback from a local model. It is NOT an official IELTS examiner assessment "
        "and cannot produce an official band score."
    ),
    metadata={"exam": "IELTS Academic"},
)


def examiner_note() -> str:
    return SPEC.disclaimer
