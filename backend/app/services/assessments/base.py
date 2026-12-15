"""Assessment framework primitives.

Subject-specific assessment systems implement an AssessmentSpec and register
it. Everything is local; no subject module calls a network service.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class Criterion:
    id: str
    label: str
    description: str
    weight: float = 1.0


@dataclass(frozen=True)
class AssessmentSpec:
    key: str
    label: str
    description: str
    criteria: list[Criterion]
    verifier: str = "rubric"  # rubric | numeric | code
    official: bool = False  # False means AI-estimated feedback, not an official score
    disclaimer: str = ""
    levels: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def prompt_fragment(self) -> str:
        criteria = "; ".join(f"{item.label} ({item.description})" for item in self.criteria)
        parts = [
            f"Assessment framework: {self.label}.",
            f"Criteria: {criteria}.",
            f"Verifier: {self.verifier}.",
        ]
        if self.disclaimer:
            parts.append(self.disclaimer)
        return " ".join(parts)

    def public(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "description": self.description,
            "criteria": [
                {"id": item.id, "label": item.label, "description": item.description, "weight": item.weight}
                for item in self.criteria
            ],
            "verifier": self.verifier,
            "official": self.official,
            "disclaimer": self.disclaimer,
            "levels": self.levels,
        }


class Assessor(Protocol):
    spec: AssessmentSpec

    def extra_context(self, level: str | None = None) -> str: ...
