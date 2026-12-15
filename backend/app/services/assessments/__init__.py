"""Subject-assessment registry.

Adding a subject means writing one module with an AssessmentSpec (and optional
deterministic verifier helpers) and registering it here. Practice generation and
grading consume the spec generically.
"""
from __future__ import annotations

from typing import Any

from . import german, gre, ielts, machine_learning, mathematics
from .base import AssessmentSpec

_SPECS = [ielts.SPEC, gre.SPEC, german.SPEC, mathematics.SPEC, machine_learning.SPEC]
_BY_KEY = {spec.key: spec for spec in _SPECS}

KIND_MAP = {
    "ielts_writing": "ielts",
    "ielts_speaking": "ielts",
    "gre_quant": "gre",
    "gre_verbal": "gre",
    "german_dialogue": "german",
    "language_dialogue": "german",
    "math": "mathematics",
    "quiz": "mathematics",
}


def all_specs() -> list[AssessmentSpec]:
    return list(_SPECS)


def get_spec(key: str) -> AssessmentSpec | None:
    return _BY_KEY.get(key)


def spec_for_kind(kind: str) -> AssessmentSpec | None:
    return _BY_KEY.get(KIND_MAP.get(kind, ""))


def public_specs() -> list[dict[str, Any]]:
    return [spec.public() for spec in _SPECS]
