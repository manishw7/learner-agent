"""Cold-start diagnostic: generate items, preserve attempts, score in Python.

Qwen writes questions and qualitative feedback. Python classifies the outcome
from the actual answer and hint usage, so a learner can never be marked
"independent" because the model was generous.
"""
from __future__ import annotations

import math
import re
import sqlite3
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import llm, memory, project, retrieval

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "your", "you", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "would", "should", "could", "about", "what",
    "when", "where", "which", "how", "why", "does", "did", "than", "then", "them", "they", "their",
    "there", "here", "also", "using", "use", "used", "one", "two", "answer", "question", "explain",
}
NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")

DIAGNOSTIC_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "expected_answer": {"type": "string"},
                    "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
                },
                "required": ["question", "expected_answer", "difficulty"],
            },
        }
    },
    "required": ["items"],
}


class DiagnosticError(ValueError):
    pass


def _tokens(text: str) -> set[str]:
    return {
        token for token in re.findall(r"[a-zA-Z0-9_]+", (text or "").lower())
        if token not in STOPWORDS and len(token) > 1
    }


def similarity(expected: str, answer: str) -> float:
    expected_tokens = _tokens(expected)
    answer_tokens = _tokens(answer)
    if not expected_tokens or not answer_tokens:
        return 0.0
    overlap = expected_tokens & answer_tokens
    recall = len(overlap) / len(expected_tokens)
    precision = len(overlap) / len(answer_tokens)
    score = 0.65 * recall + 0.35 * precision
    expected_numbers = [float(n) for n in NUMBER_RE.findall(expected)]
    answer_numbers = [float(n) for n in NUMBER_RE.findall(answer)]
    if expected_numbers and answer_numbers:
        hits = sum(
            1 for number in expected_numbers
            if any(abs(number - candidate) <= max(0.001, abs(number) * 0.01) for candidate in answer_numbers)
        )
        if hits == len(expected_numbers):
            score = max(score, 0.85)
    return round(min(1.0, score), 3)


def classify(similarity_score: float, hint_level: int, answer: str) -> str:
    if not (answer or "").strip():
        return "unsolved"
    if hint_level == 0 and similarity_score >= 0.55:
        return "independent"
    if hint_level >= 4:
        return "with_hint"
    if hint_level > 0 and similarity_score >= 0.35:
        return "with_hint"
    return "unsolved"


def start_run(conn: sqlite3.Connection, project_id: int, question_count: int = 5) -> dict[str, Any]:
    proj = project.get_project(conn, project_id)
    question_count = max(3, min(question_count, 8))
    memory_context = memory.context_for_prompt(
        conn, project_id=project_id, query=f"prior knowledge {proj['objective']}", limit=4
    )
    prompt = "\n\n".join(part for part in [
        project.snapshot_for_prompt(conn, project_id),
        memory_context,
        f"Create exactly {question_count} diagnostic questions that test the prerequisites and core ideas "
        "of this objective, from easy to hard. They must be answerable in writing, without tools or code "
        "execution. For each, provide a concise expected answer that a strict grader could use. "
        "Keep every question under 40 words and every expected answer under 60 words. "
        "Do not include hints in the question. Return JSON matching the schema.",
    ] if part)
    data = llm.chat_json(
        conn, prompt,
        system="You design fair cold-start diagnostics. You never flatter the learner and never reveal answers in questions.",
        schema=DIAGNOSTIC_SCHEMA, temperature=0.5, num_predict=3000,
    )
    items = [item for item in (data.get("items") or []) if item.get("question") and item.get("expected_answer")]
    if not items:
        raise llm.LLMError("The model returned no diagnostic questions")
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO diagnostic_runs(project_id, objective_snapshot, created_at) VALUES(?,?,?)",
        (project_id, proj["objective"] or proj["description"], stamp),
    )
    run_id = int(cursor.lastrowid)
    for index, item in enumerate(items[:question_count]):
        conn.execute(
            "INSERT INTO diagnostic_items(run_id, project_id, question, expected_answer, order_index, created_at) "
            "VALUES(?,?,?,?,?,?)",
            (run_id, project_id, str(item["question"])[:4000], str(item["expected_answer"])[:4000], index, stamp),
        )
    conn.commit()
    return get_run(conn, run_id)


def get_run(conn: sqlite3.Connection, run_id: int) -> dict[str, Any]:
    run = conn.execute("SELECT * FROM diagnostic_runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        raise DiagnosticError("Diagnostic not found")
    items = conn.execute(
        "SELECT * FROM diagnostic_items WHERE run_id = ? ORDER BY order_index", (run_id,)
    ).fetchall()
    completed = run["status"] == "completed"
    result = dict(run)
    result["weaknesses"] = json_loads(result["weaknesses"], [])
    result["strengths"] = json_loads(result["strengths"], [])
    result["items"] = []
    for item in items:
        data = dict(item)
        answered = data["answer"] is not None
        if not answered and not completed:
            data.pop("expected_answer", None)
        result["items"].append(data)
    answered = [item for item in items if item["answer"] is not None]
    result["progress"] = {"answered": len(answered), "total": len(items)}
    result["scores"] = _scores(answered)
    return result


def _scores(items: list[sqlite3.Row]) -> dict[str, Any]:
    counts = {"independent": 0, "with_hint": 0, "unsolved": 0}
    for item in items:
        if item["outcome"] in counts:
            counts[item["outcome"]] += 1
    total = len(items)
    return {
        "total": total,
        **counts,
        "accuracy": round((counts["independent"] + 0.5 * counts["with_hint"]) / total, 3) if total else 0.0,
        "hint_dependence": round(counts["with_hint"] / total, 3) if total else 0.0,
    }


def list_runs(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, project_id, status, summary, created_at, completed_at FROM diagnostic_runs "
        "WHERE project_id = ? ORDER BY id DESC", (project_id,)
    ).fetchall()
    return [dict(row) for row in rows]


def get_hint(conn: sqlite3.Connection, item_id: int, level: int) -> dict[str, Any]:
    level = max(1, min(4, level))
    item = conn.execute(
        "SELECT d.*, r.status AS run_status FROM diagnostic_items d JOIN diagnostic_runs r ON r.id = d.run_id "
        "WHERE d.id = ?", (item_id,)
    ).fetchone()
    if not item:
        raise DiagnosticError("Diagnostic item not found")
    if item["run_status"] != "in_progress":
        raise DiagnosticError("This diagnostic is already finished")
    if item["answer"] is not None:
        raise DiagnosticError("This question has already been answered")
    if level == 4:
        hint = (
            "Full explanation (level 4). A complete answer is:\n\n"
            f"{item['expected_answer']}\n\nStudy it, then answer the question in your own words."
        )
    else:
        instructions = {
            1: "Give a direction-only hint: point to the relevant concept or a clue. Do not reason through it.",
            2: "Give a guided-reasoning hint: identify the next logical step, but do not solve it.",
            3: "Give a simpler analogous example that illuminates the idea, without solving the original question.",
        }[level]
        data = llm.chat_json(
            conn,
            f"Question: {item['question']}\nExpected answer (do NOT reveal): {item['expected_answer']}\n{instructions}\n"
            "Return JSON with one key 'hint'.",
            system="You are a tutor giving a minimal progressive hint. Never reveal the final answer.",
            schema={"type": "object", "properties": {"hint": {"type": "string"}}, "required": ["hint"]},
            temperature=0.4,
            num_predict=350,
        )
        hint = str(data.get("hint") or "Re-read the question and identify what is being asked.")
    conn.execute(
        "UPDATE diagnostic_items SET hint_level = MAX(hint_level, ?) WHERE id = ?", (level, item_id)
    )
    conn.commit()
    return {"item_id": item_id, "level": level, "hint": hint}


def answer_item(
    conn: sqlite3.Connection,
    item_id: int,
    *,
    answer: str,
    confidence: float | None = None,
) -> dict[str, Any]:
    item = conn.execute(
        "SELECT d.*, r.status AS run_status FROM diagnostic_items d JOIN diagnostic_runs r ON r.id = d.run_id "
        "WHERE d.id = ?", (item_id,)
    ).fetchone()
    if not item:
        raise DiagnosticError("Diagnostic item not found")
    if item["run_status"] != "in_progress":
        raise DiagnosticError("This diagnostic is already finished")
    answer = (answer or "").strip()[:8000]
    sim = similarity(item["expected_answer"], answer)
    outcome = classify(sim, int(item["hint_level"]), answer)
    if confidence is not None:
        confidence = max(0.0, min(1.0, float(confidence)))

    feedback = {
        "feedback": (
            f"Your answer overlaps the expected answer by {int(sim * 100)}%. "
            + ("Solid." if outcome == "independent" else "There are gaps to examine.")
        ),
        "misconception": None,
        "error_category": None,
    }
    try:
        data = llm.chat_json(
            conn,
            f"Question: {item['question']}\nExpected answer: {item['expected_answer']}\n"
            f"Learner answer: {answer or '(blank)'}\nHint level used: {item['hint_level']}\n"
            f"Self-reported confidence: {confidence}\n"
            "Give concise, specific feedback (2-3 sentences). Name the misconception if there is one. "
            "Return JSON with keys feedback (string), misconception (string or null), "
            "error_category (one of: conceptual, procedural, factual, careless, prerequisite_gap, or null).",
            system="You are a strict but supportive diagnostic grader. Judge the answer against the expected answer.",
            schema={
                "type": "object",
                "properties": {
                    "feedback": {"type": "string"},
                    "misconception": {"type": "string"},
                    "error_category": {"type": "string"},
                },
                "required": ["feedback", "misconception", "error_category"],
            },
            temperature=0.2,
            num_predict=450,
        )
        misconception = data.get("misconception")
        if isinstance(misconception, str) and misconception.strip().lower() in {"", "null", "none", "n/a"}:
            misconception = None
        feedback.update({
            "feedback": str(data.get("feedback") or feedback["feedback"])[:2000],
            "misconception": misconception,
            "error_category": data.get("error_category"),
        })
    except (llm.LLMError, llm.OllamaError):
        pass  # Deterministic feedback is already available.

    conn.execute(
        "UPDATE diagnostic_items SET answer = ?, confidence = ?, outcome = ?, feedback = ?, misconception = ?, "
        "answered_at = ? WHERE id = ?",
        (answer, confidence, outcome, feedback["feedback"], feedback["misconception"], now_iso(), item_id),
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM diagnostic_items WHERE id = ?", (item_id,)).fetchone()
    return {
        **dict(updated),
        "similarity": sim,
        "error_category": feedback.get("error_category"),
    }


def finish_run(conn: sqlite3.Connection, run_id: int) -> dict[str, Any]:
    run = conn.execute("SELECT * FROM diagnostic_runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        raise DiagnosticError("Diagnostic not found")
    if run["status"] == "completed":
        return get_run(conn, run_id)
    items = conn.execute(
        "SELECT * FROM diagnostic_items WHERE run_id = ? ORDER BY order_index", (run_id,)
    ).fetchall()
    answered = [item for item in items if item["answer"] is not None]
    if not answered:
        raise DiagnosticError("Answer at least one question before finishing")
    scores = _scores(answered)
    weaknesses: list[str] = []
    strengths: list[str] = []
    for item in answered:
        label = item["question"][:160]
        if item["outcome"] == "independent":
            strengths.append(label)
        else:
            weakness = item["misconception"] or label
            weaknesses.append(str(weakness))
    summary = (
        f"{scores['independent']} of {scores['total']} answered independently, "
        f"{scores['with_hint']} with hints, {scores['unsolved']} unsolved."
    )
    try:
        data = llm.chat_json(
            conn,
            f"Diagnostic questions and outcomes:\n" + "\n".join(
                f"- Q: {item['question']}\n  Answer: {item['answer']}\n  Outcome: {item['outcome']}\n"
                f"  Confidence: {item['confidence']}\n  Misconception: {item['misconception']}"
                for item in answered
            ) + "\n\nWrite an honest 3-5 sentence summary of what the learner knows and what they don't. "
            "List 2-6 concrete weaknesses and 1-4 strengths. Prioritise what to learn next for the objective. "
            "Return JSON with keys summary, weaknesses (array), strengths (array).",
            system="You are a learning diagnostician. Base claims only on the recorded answers. Do not flatter.",
            schema={
                "type": "object",
                "properties": {
                    "summary": {"type": "string"},
                    "weaknesses": {"type": "array", "items": {"type": "string"}},
                    "strengths": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["summary", "weaknesses", "strengths"],
            },
            temperature=0.3,
            num_predict=900,
        )
        summary = str(data.get("summary") or summary)[:3000]
        weaknesses = [str(item)[:300] for item in (data.get("weaknesses") or [])][:8] or weaknesses
        strengths = [str(item)[:300] for item in (data.get("strengths") or [])][:8] or strengths
    except (llm.LLMError, llm.OllamaError):
        pass
    conn.execute(
        "UPDATE diagnostic_runs SET status = 'completed', summary = ?, weaknesses = ?, strengths = ?, "
        "completed_at = ? WHERE id = ?",
        (summary, json_dumps(weaknesses), json_dumps(strengths), now_iso(), run_id),
    )
    conn.commit()
    memory.add_memory(
        conn,
        project_id=run["project_id"],
        layer="project",
        content=(
            f"Diagnostic completed: {summary} Weaknesses: {'; '.join(weaknesses)[:600]}. "
            f"Strengths: {'; '.join(strengths)[:400]}."
        ),
        importance=0.85,
        source="diagnostic",
        meta={"run_id": run_id, "scores": scores},
    )
    return get_run(conn, run_id)


__all__ = [
    "DiagnosticError", "answer_item", "classify", "finish_run", "get_hint", "get_run",
    "list_runs", "similarity", "start_run",
]
