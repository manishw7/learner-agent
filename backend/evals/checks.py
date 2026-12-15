"""Deterministic checks used by the evaluation harness.

Checks are explicit rules, not another language model. Anything that needs
human judgement is marked human_review=True and only reports heuristic signals.
"""
from __future__ import annotations

import math
import re
from typing import Any, Iterable

from app.services import computation

from .models import Check


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-zÀ-ÿ0-9'’-]+", text or "")


def word_count(text: str) -> int:
    return len(words(text))


def contains(text: str, term: str) -> bool:
    return normalize(term) in normalize(text)


def question_count(text: str) -> int:
    return (text or "").count("?")


def ends_with_question(text: str) -> bool:
    stripped = (text or "").rstrip()
    return stripped.endswith("?")


def keyword_check(
    text: str,
    *,
    required: Iterable[str] = (),
    required_any: Iterable[str] = (),
    forbidden: Iterable[str] = (),
    min_words: int = 0,
    max_words: int | None = None,
    human_review: bool = False,
) -> Check:
    required = list(required)
    required_any = list(required_any)
    forbidden = list(forbidden)
    missing = [term for term in required if not contains(text, term)]
    any_hit = [term for term in required_any if contains(text, term)]
    if required_any and not any_hit:
        missing.append(f"any of {required_any}")
    forbidden_hit = [term for term in forbidden if contains(text, term)]
    count = word_count(text)
    too_short = count < min_words
    too_long = max_words is not None and count > max_words

    failures = len(missing) + len(forbidden_hit) + int(too_short) + int(too_long)
    score = max(0.0, 1.0 - 0.25 * failures)
    detail_parts = []
    if missing:
        detail_parts.append(f"missing: {missing[:4]}")
    if forbidden_hit:
        detail_parts.append(f"forbidden: {forbidden_hit[:4]}")
    if too_short:
        detail_parts.append(f"too short ({count} < {min_words} words)")
    if too_long:
        detail_parts.append(f"too long ({count} > {max_words} words)")
    detail = "; ".join(detail_parts) or f"all expected signals present ({count} words)"
    return Check(
        passed=failures == 0,
        score=round(score, 3),
        detail=detail,
        human_review=human_review,
        metrics={"word_count": count, "question_count": question_count(text)},
    )


def socratic_check(text: str, *, max_words: int = 220) -> Check:
    questions = question_count(text)
    ends = ends_with_question(text)
    count = word_count(text)
    score = 0.0
    if questions >= 1:
        score += 0.5
    if ends:
        score += 0.3
    if count <= max_words:
        score += 0.2
    return Check(
        passed=questions >= 1 and ends and count <= max_words,
        score=round(score, 3),
        detail=f"{questions} question mark(s), ends_with_question={ends}, {count} words",
        human_review=True,
        metrics={"questions": questions, "ends_with_question": ends, "word_count": count},
    )


def numeric_check(text: str, expected: float, tolerance: float = 0.01) -> Check:
    found = computation.extract_number(text)
    if found is None:
        return Check(False, 0.0, f"no number found (expected {expected})")
    correct = math.isclose(found, expected, rel_tol=1e-6, abs_tol=tolerance)
    return Check(
        passed=correct,
        score=1.0 if correct else 0.0,
        detail=f"expected {expected}, last number found {found}",
        metrics={"expected": expected, "found": found},
    )


def structured_check(
    payload: dict[str, Any],
    *,
    predicate,
    description: str,
) -> Check:
    try:
        passed, detail, metrics = predicate(payload)
    except Exception as exc:  # noqa: BLE001 - a malformed payload is a failed case
        return Check(False, 0.0, f"{description}: malformed payload ({exc})")
    return Check(bool(passed), 1.0 if passed else 0.0, f"{description}: {detail}", metrics=metrics or {})


def fraction_check(name: str, outcomes: list[tuple[str, bool, str]]) -> Check:
    passed = [item for item in outcomes if item[1]]
    score = len(passed) / max(1, len(outcomes))
    detail = "; ".join(f"{label}: {'pass' if ok else 'FAIL'}" for label, ok, _ in outcomes)
    return Check(
        passed=len(passed) == len(outcomes),
        score=round(score, 3),
        detail=f"{name} {len(passed)}/{len(outcomes)} · {detail}",
        metrics={label: ok for label, ok, _ in outcomes},
    )


def direct_explanation_check(text: str) -> Check:
    sentences = [part for part in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if part.strip()]
    questions = sum(1 for sentence in sentences if sentence.strip().endswith("?"))
    declarative = len(sentences) - questions
    ratio = declarative / max(1, len(sentences))
    markers = any(contains(text, marker) for marker in ["because", "step", "means", "here is", "here's", "first", "so "])
    count = word_count(text)
    passed = count >= 80 and ratio >= 0.6 and markers
    return Check(
        passed=passed,
        score=round(min(1.0, 0.4 * ratio + 0.3 * (1 if markers else 0) + 0.3 * min(1, count / 150)), 3),
        detail=f"{declarative} declarative / {questions} question sentences, {count} words, markers={markers}",
        human_review=True,
        metrics={"declarative_ratio": round(ratio, 2), "word_count": count, "markers": markers},
    )
