"""Shared types for the teaching-quality evaluation harness."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any, Callable

PROMPT_VERSION = "eval-1"

CATEGORY_NAMES = {
    "A": "Factual explanation accuracy",
    "B": "Socratic questioning quality",
    "C": "Misconception detection",
    "D": "Progressive hint quality",
    "E": "Curriculum relevance",
    "F": "Question-generation correctness",
    "G": "Mathematical answer verification",
    "H": "Appropriate difficulty",
    "I": "Project-memory retrieval accuracy",
    "J": "Tool selection and calling reliability",
    "K": "Independent vs hint-assisted answers",
    "L": "Recognising when to explain directly",
}


@dataclass
class Check:
    passed: bool
    score: float
    detail: str
    human_review: bool = False
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass
class Case:
    id: str
    category: str
    title: str
    kind: str  # chat | structured | agent | deterministic
    expected: str
    prompt: str = ""
    system: str = ""
    schema: dict[str, Any] | None = None
    max_tokens: int = 700
    check: Callable[[Any], Check] | None = None
    deterministic: Callable[[sqlite3.Connection], Check] | None = None
    setup: Callable[[sqlite3.Connection], None] | None = None
    human_review: bool = False
    deep_ok: bool = True


@dataclass
class EvalResult:
    case_id: str
    category: str
    title: str
    mode: str
    model: str
    settings: dict[str, Any]
    prompt_version: str
    expected: str
    passed: bool
    score: float
    detail: str
    latency_s: float
    human_review: bool
    response: str
    skipped: bool = False
    skip_reason: str | None = None
    metrics: dict[str, Any] = field(default_factory=dict)
