"""Adaptive practice engine.

Exercise generation and qualitative grading use the local model. Numeric
answers are checked and code exercises are executed by Python, never trusted
to the model.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import computation, llm, memory, mistakes, project, retrieval, sandbox, xp
from .assessments import gre as gre_assessment
from .assessments import spec_for_kind

KINDS: dict[str, dict[str, str]] = {
    "quiz": {"label": "Quiz", "verification": "llm"},
    "explain": {"label": "Conceptual explanation", "verification": "llm"},
    "math": {"label": "Mathematics", "verification": "numeric"},
    "coding": {"label": "Coding exercise", "verification": "code"},
    "case_study": {"label": "Case study", "verification": "llm"},
    "interview": {"label": "Interview simulation", "verification": "llm"},
    "language_dialogue": {"label": "Language dialogue", "verification": "llm"},
    "roleplay": {"label": "Interactive roleplay", "verification": "llm"},
    "prediction": {"label": "Prediction exercise", "verification": "llm"},
    "teach_back": {"label": "Teach-back assessment", "verification": "llm"},
    "ielts_writing": {"label": "IELTS writing", "verification": "llm"},
    "ielts_speaking": {"label": "IELTS speaking", "verification": "llm"},
    "gre_quant": {"label": "GRE quantitative", "verification": "numeric"},
    "gre_verbal": {"label": "GRE verbal", "verification": "llm"},
    "german_dialogue": {"label": "German dialogue", "verification": "llm"},
}

EXERCISE_SCHEMA = {
    "type": "object",
    "properties": {
        "prompt": {"type": "string"},
        "expected_answer": {"type": "string"},
        "rubric": {"type": "string"},
        "verification": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": ["none", "numeric", "code"]},
                "value": {"type": "string"},
                "tolerance": {"type": "string"},
                "tests": {"type": "string"},
                "starter_code": {"type": "string"},
            },
            "required": ["type", "value", "tolerance", "tests", "starter_code"],
        },
        "concepts": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["prompt", "expected_answer", "rubric", "verification", "concepts"],
}

EVALUATION_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "number"},
        "feedback": {"type": "string"},
        "error_category": {"type": "string"},
        "misconception": {"type": "string"},
        "concepts": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["score", "feedback", "error_category", "misconception", "concepts"],
}

KIND_INSTRUCTIONS = {
    "quiz": "A short-answer or multiple-choice quiz question with a clear correct answer.",
    "explain": "Ask the learner to explain a concept in their own words, with a case where it applies.",
    "math": "A mathematics problem with an exact numeric final answer. Provide the numeric value.",
    "coding": "A small Python coding task. Provide a starter snippet, a reference solution and 2-5 assert-based tests that call the function the learner must write. Tests run in the sandbox after the learner's code.",
    "case_study": "A realistic case with a decision to justify. The rubric should reward reasoning, not buzzwords.",
    "interview": "An interview question appropriate to the project, with follow-up expectations.",
    "language_dialogue": "A realistic dialogue prompt in the target language. Include a short scenario and ask the learner to reply in character.",
    "roleplay": "A roleplay situation with a counterpart who has goals and constraints.",
    "prediction": "Show a situation and ask for a prediction plus the reason before the outcome is revealed.",
    "teach_back": "Ask the learner to teach a concept to a beginner. The rubric checks clarity, correctness and examples.",
    "ielts_writing": "An IELTS-style writing task (Task 2). The rubric must follow the four IELTS criteria.",
    "ielts_speaking": "An IELTS-style speaking part 2 cue card with bullet prompts.",
    "gre_quant": "A GRE quantitative comparison or problem-solving question with one numeric answer.",
    "gre_verbal": "A GRE verbal question (text completion, sentence equivalence or reading comprehension).",
    "german_dialogue": "A German everyday conversation prompt (A1-B2 as fits the project), with role instructions.",
}


def _context(conn: sqlite3.Connection, project_id: int, query: str, module_id: int | None = None) -> str:
    proj = project.get_project(conn, project_id)
    pieces = [project.snapshot_for_prompt(conn, project_id)]
    if module_id:
        module = conn.execute("SELECT title, objectives FROM modules WHERE id = ? AND project_id = ?", (module_id, project_id)).fetchone()
        if module:
            pieces.append(f"Module focus: {module['title']}. Objectives: {module['objectives']}")
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=query, limit=5)
    if memory_context:
        pieces.append(memory_context)
    library_context = retrieval.context_for_prompt(conn, project_id=project_id, query=query, limit=4, max_chars=3000)
    if library_context:
        pieces.append(library_context)
    pieces.append(f"Project name: {proj['name']}")
    return "\n\n".join(pieces)


def generate_exercise(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    kind: str = "quiz",
    difficulty: str = "medium",
    topic: str = "",
    module_id: int | None = None,
    mastery_node_id: int | None = None,
) -> dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"Unknown exercise kind: {kind}")
    if difficulty not in {"easy", "medium", "hard"}:
        difficulty = "medium"
    query = f"{topic} {KINDS[kind]['label']} exercise"
    assessment = spec_for_kind(kind)
    prompt = "\n\n".join([
        _context(conn, project_id, query, module_id),
        f"Create ONE {KINDS[kind]['label']} exercise at {difficulty} difficulty"
        + (f" about: {topic}" if topic else "") + ".",
        KIND_INSTRUCTIONS[kind],
        assessment.prompt_fragment() if assessment else "",
        "The expected_answer is for the grader only; the learner never sees it before submitting. "
        "Keep the prompt under 150 words. For verification.type 'numeric', put the exact numeric answer in "
        "value and a tolerance (e.g. 0.01). For 'code', put at most 6 assert statements in tests and a short "
        "starter_code; value/tolerance can be empty strings. "
        "For all other kinds use type 'none' and empty value/tolerance/tests/starter_code strings. "
        "The rubric must state what earns partial credit. Return JSON matching the schema.",
    ])
    data = llm.chat_json(
        conn, prompt,
        system=(
            "You are an exam writer for one learner. Exercises must be solvable from the prompt alone, "
            "unambiguous, and calibrated to the learner's level. Never include the answer in the prompt. "
            "Never use the learner's private data in the exercise."
        ),
        schema=EXERCISE_SCHEMA, temperature=0.6, num_predict=2400,
    )
    verification = data.get("verification") or {}
    v_type = verification.get("type") if verification.get("type") in {"none", "numeric", "code"} else "none"
    value = str(verification.get("value") or "").strip()
    tolerance = str(verification.get("tolerance") or "").strip()
    tests = str(verification.get("tests") or "").strip()
    starter = str(verification.get("starter_code") or "").strip()
    if v_type == "numeric":
        try:
            float(value)
        except ValueError:
            v_type = "none"
    if v_type == "code" and not tests:
        v_type = "none"
    calibration_warning = None
    if assessment and assessment.key == "gre" and kind == "gre_quant":
        report = gre_assessment.validate_quant_item(value if v_type == "numeric" else None)
        if not report.get("valid"):
            calibration_warning = report.get("reason", "This quantitative item could not be verified numerically.")
    verification = {
        "type": v_type,
        "value": value,
        "tolerance": tolerance,
        "tests": tests[:6000],
        "starter_code": starter[:4000],
        "concepts": [str(item)[:120] for item in (data.get("concepts") or [])][:8],
        "assessment": assessment.public() if assessment else None,
        "calibration_warning": calibration_warning,
        "mastery_node_id": mastery_node_id,
    }
    cursor = conn.execute(
        "INSERT INTO exercises(project_id, kind, difficulty, prompt, expected_answer, rubric, verification, created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (
            project_id, kind, difficulty, str(data.get("prompt") or "").strip()[:8000],
            str(data.get("expected_answer") or "").strip()[:8000],
            str(data.get("rubric") or "").strip()[:4000],
            json_dumps(verification), now_iso(),
        ),
    )
    conn.commit()
    exercise = conn.execute("SELECT * FROM exercises WHERE id = ?", (cursor.lastrowid,)).fetchone()
    result = dict(exercise)
    result.pop("expected_answer", None)
    result.pop("rubric", None)
    stored_verification = json_loads(result["verification"], {})
    result["verification"] = {
        "type": stored_verification.get("type", "none"),
        "starter_code": stored_verification.get("starter_code", "") if stored_verification.get("type") == "code" else "",
        "concepts": stored_verification.get("concepts", []),
    }
    result["assessment"] = stored_verification.get("assessment")
    result["calibration_warning"] = stored_verification.get("calibration_warning")
    return result


def get_exercise(conn: sqlite3.Connection, exercise_id: int, include_solution: bool = False) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    if not row:
        raise ValueError("Exercise not found")
    result = dict(row)
    result["verification"] = json_loads(result["verification"], {})
    if not include_solution:
        result.pop("expected_answer", None)
        result.pop("rubric", None)
        result["verification"].pop("tests", None)
    return result


def list_exercises(conn: sqlite3.Connection, project_id: int, limit: int = 100) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, kind, difficulty, prompt, created_at FROM exercises WHERE project_id = ? ORDER BY id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [dict(row) for row in rows]


def _record_mistake_from_exercise(
    conn: sqlite3.Connection,
    exercise: sqlite3.Row,
    answer: str,
    hint_level: int,
    feedback: str,
    error_category: str | None,
    misconception: str | None,
    concepts: list[str],
) -> int:
    return mistakes.record_mistake(
        conn,
        project_id=exercise["project_id"],
        task=exercise["prompt"][:1200],
        learner_answer=answer[:3000],
        correct_explanation=(exercise["expected_answer"] or feedback)[:3000],
        hint_level=hint_level,
        error_category=error_category or "conceptual",
        related_concepts=concepts,
        retest_question=f"Reattempt without help: {exercise['prompt'][:400]}",
        source="practice",
    )


def submit_attempt(
    conn: sqlite3.Connection,
    exercise_id: int,
    *,
    answer: str,
    hint_level: int = 0,
) -> dict[str, Any]:
    exercise = conn.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    if not exercise:
        raise ValueError("Exercise not found")
    answer = (answer or "").strip()
    if not answer:
        raise ValueError("Answer cannot be empty")
    hint_level = max(0, min(4, int(hint_level)))
    verification = json_loads(exercise["verification"], {})
    v_type = verification.get("type", "none")
    assessment = spec_for_kind(exercise["kind"])
    score = 0.0
    feedback = ""
    error_category: str | None = None
    misconception: str | None = None
    concepts = [str(c) for c in verification.get("concepts", [])]
    checks: dict[str, Any] = {"verification_type": v_type}
    independent = hint_level == 0

    if v_type == "numeric":
        expected = float(verification.get("value") or 0)
        tolerance = float(verification.get("tolerance") or 0.01)
        check = computation.check_numeric(answer, expected, tolerance)
        score = 1.0 if check["correct"] else 0.0
        checks["numeric"] = check
        feedback = (
            "The numeric answer matches the independently computed value."
            if check["correct"] else
            f"Expected {expected} (tolerance {tolerance}); your answer was parsed as {check.get('found')}."
        )
    elif v_type == "code":
        run = sandbox.run_python(answer, verification.get("tests") or "")
        checks["sandbox"] = {key: run[key] for key in ("ok", "exit_code", "timed_out", "duration_ms", "network_isolated")}
        checks["sandbox"]["stdout"] = run["stdout"][:3000]
        checks["sandbox"]["stderr"] = run["stderr"][:3000]
        score = 1.0 if run["ok"] else 0.0
        feedback = (
            "All checks passed in the sandbox."
            if run["ok"] else
            f"The checks failed (exit {run['exit_code']}). Read the error output carefully:\n```\n{run['stderr'][:1200]}\n```"
        )
    else:
        data = llm.chat_json(
            conn,
            f"Exercise:\n{exercise['prompt']}\n\nRubric:\n{exercise['rubric']}\n\n"
            + (f"Assessment framework:\n{assessment.prompt_fragment()}\n\n" if assessment else "")
            + f"Reference answer:\n{exercise['expected_answer']}\n\nLearner answer:\n{answer}\n\n"
            f"Hint level used: {hint_level}\n"
            "Grade strictly against the rubric. score is 0 to 1 in 0.1 steps. Feedback: 2-4 sentences that name "
            "what was right, what was wrong and what to do next. error_category in "
            "conceptual/procedural/factual/careless/prerequisite_gap. misconception: one sentence or empty. "
            "concepts: the specific concepts involved. Return JSON.",
            system="You are a strict, fair examiner. Reward correct reasoning, not length or confidence.",
            schema=EVALUATION_SCHEMA, temperature=0.2, num_predict=700,
        )
        score = max(0.0, min(1.0, float(data.get("score") or 0)))
        feedback = str(data.get("feedback") or "")[:3000]
        error_category = str(data.get("error_category") or "")[:80] or None
        misconception = str(data.get("misconception") or "")[:500] or None
        concepts = concepts or [str(item)[:120] for item in (data.get("concepts") or [])][:8]
        checks["llm_graded"] = True
        if assessment and assessment.key == "ielts":
            feedback = f"{feedback}\n\n{assessment.disclaimer}"

    attempt_cursor = conn.execute(
        "INSERT INTO attempts(exercise_id, project_id, answer, score, feedback, error_category, misconception, "
        "hint_level, independent, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (exercise_id, exercise["project_id"], answer[:8000], score, feedback, error_category, misconception,
         hint_level, 1 if independent else 0, now_iso()),
    )
    mistake_id = None
    if score < 0.6:
        mistake_id = _record_mistake_from_exercise(
            conn, exercise, answer, hint_level, feedback, error_category, misconception, concepts
        )
    xp_awarded = 0
    if score >= 0.8:
        xp_awarded = 6 if independent else 3
        xp.award(conn, exercise["project_id"], "practice", xp_awarded,
                 "Independent practice" if independent else "Practice with help")
        xp.mark_activity(conn, practice=1)
    conn.commit()
    node_id = verification.get("mastery_node_id")
    if node_id:
        from . import mastery

        try:
            mastery.record_evidence(
                conn, int(node_id), kind="practice", score=score, independent=independent,
                source_type="exercise", source_id=exercise_id, note=feedback[:300],
            )
        except ValueError:
            pass
    return {
        "attempt": dict(conn.execute("SELECT * FROM attempts WHERE id = ?", (attempt_cursor.lastrowid,)).fetchone()),
        "score": score,
        "feedback": feedback,
        "expected_answer": exercise["expected_answer"],
        "checks": checks,
        "mistake_id": mistake_id,
        "xp_awarded": xp_awarded,
        "independent": independent,
        "assessment": assessment.public() if assessment else None,
    }


def attempt_history(conn: sqlite3.Connection, project_id: int, limit: int = 100) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT a.id, a.exercise_id, a.score, a.hint_level, a.independent, a.created_at, e.kind, e.prompt "
        "FROM attempts a JOIN exercises e ON e.id = a.exercise_id WHERE a.project_id = ? "
        "ORDER BY a.id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [dict(row) for row in rows]


def generate_flashcards(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    topic: str,
    count: int = 3,
    extra_tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    from . import flashcards

    count = max(1, min(count, 8))
    context = _context(conn, project_id, topic)
    data = llm.chat_json(
        conn,
        f"{context}\n\nCreate {count} high-quality flashcards about: {topic}\n"
        "Each card tests one idea, is answerable without context, and avoids trivia. "
        "Return JSON with key 'cards' (array of objects with front and back).",
        system="You write concise spaced-repetition cards. Prefer understanding over memorised wording.",
        schema={
            "type": "object",
            "properties": {
                "cards": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"front": {"type": "string"}, "back": {"type": "string"}},
                        "required": ["front", "back"],
                    },
                }
            },
            "required": ["cards"],
        },
        temperature=0.5,
        num_predict=900,
    )
    created = []
    for card in (data.get("cards") or [])[:count]:
        if card.get("front") and card.get("back"):
            created.append(flashcards.create_card(
                conn, project_id=project_id, front=str(card["front"]), back=str(card["back"]),
                source="ai", tags=[topic[:50], *(extra_tags or [])],
            ))
    if not created:
        raise llm.LLMError("The model returned no usable flashcards")
    return created
