"""IELTS Academic learning template.

One framework row per IELTS project plus a nine-branch Mastery Path, band-aware
feedback, reading/listening generation, revision cards, a weekly planner and a
mock-exam structure.

Scoring honesty rules enforced here:
- Bands are AI estimates from explicit criteria, never official examiner scores.
- Percentages are never converted into bands.
- Pronunciation is not assessed from text.
- An overall band is only computed from criterion-derived section bands, and is
  still labelled estimated.
"""
from __future__ import annotations

from ..errors import NotFoundError

import json
import sqlite3
from datetime import date
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import flashcards, llm, mastery, memory, project, question_bank

SKILLS = ["Listening", "Reading", "Writing Task 1", "Writing Task 2", "Speaking", "Grammar", "Vocabulary", "Exam Strategy", "Full Mock Examination"]

BLUEPRINT: list[dict[str, Any]] = [
    {"name": "Grammar foundations", "kind": "concept", "prerequisites": [],
     "explanation": "Accurate tense, agreement, articles and complex sentence control.",
     "objectives": ["Use a range of complex structures accurately", "Self-correct common errors"],
     "diagnostic_question": "Correct this sentence and explain why: 'The informations given by the graph are show a increase.'"},
    {"name": "Vocabulary foundations", "kind": "memory", "prerequisites": [],
     "explanation": "Academic word families, collocation and paraphrase.",
     "objectives": ["Paraphrase without changing meaning", "Use topic-specific academic vocabulary"],
     "diagnostic_question": "Paraphrase: 'The number of people who used the internet rose sharply.'"},
    {"name": "Listening", "kind": "procedure", "prerequisites": ["Grammar foundations", "Vocabulary foundations"],
     "explanation": "Section timing, prediction, spelling and note completion.",
     "objectives": ["Predict answers before audio", "Spell answers accurately"],
     "diagnostic_question": "You hear 'The course starts on the fourteenth of March.' What do you write for a date field?"},
    {"name": "Reading", "kind": "procedure", "prerequisites": ["Grammar foundations", "Vocabulary foundations"],
     "explanation": "Skimming, scanning, True/False/Not Given discipline and time allocation.",
     "objectives": ["Distinguish False from Not Given", "Finish 3 passages in 60 minutes"],
     "diagnostic_question": "The passage says 'many students prefer online classes'. The statement says 'all students prefer online classes'. True, False or Not Given, and why?"},
    {"name": "Writing Task 1", "kind": "procedure", "prerequisites": ["Grammar foundations", "Vocabulary foundations"],
     "explanation": "Selecting and reporting key features of charts, tables, maps and processes.",
     "objectives": ["Write a clear overview", "Compare data with accurate numbers"],
     "diagnostic_question": "What must a Task 1 overview contain, and what should it NOT contain?"},
    {"name": "Writing Task 2", "kind": "procedure", "prerequisites": ["Grammar foundations", "Vocabulary foundations"],
     "explanation": "Position, argument development, cohesion and paragraphing.",
     "objectives": ["Address every part of the task", "Develop one idea per paragraph"],
     "diagnostic_question": "Read this task: 'Some people think exams are unfair. Discuss both views and give your opinion.' What must you include?"},
    {"name": "Speaking", "kind": "procedure", "prerequisites": ["Grammar foundations", "Vocabulary foundations"],
     "explanation": "Part 1 fluency, Part 2 long turn, Part 3 abstraction and interaction.",
     "objectives": ["Speak 90 seconds on a cue card", "Justify opinions with examples"],
     "diagnostic_question": "Part 2: describe a skill you learned. What structure would you use for a 90-second answer?"},
    {"name": "Exam Strategy", "kind": "design", "prerequisites": ["Listening", "Reading", "Writing Task 1", "Writing Task 2", "Speaking"],
     "explanation": "Timing, question ordering, transfer time and managing one bad section.",
     "objectives": ["Allocate 60 minutes across reading passages", "Use the writing time split"],
     "diagnostic_question": "How would you split 60 minutes for Writing Task 1 + Task 2, and why?"},
    {"name": "Full mock examination", "kind": "design", "prerequisites": ["Exam Strategy"],
     "explanation": "A complete timed run followed by evidence-based error analysis.",
     "objectives": ["Complete all sections under time", "Turn errors into a revision list"],
     "diagnostic_question": "What will you do differently in the mock than in a normal practice session?"},
]


class IeltsError(ValueError):
    pass


WRITING_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "task_band": {"type": "number"},
        "coherence_band": {"type": "number"},
        "lexical_band": {"type": "number"},
        "grammar_band": {"type": "number"},
        "criterion_feedback": {"type": "array", "items": {"type": "string"}},
        "grammar_errors": {"type": "array", "items": {"type": "string"}},
        "vocabulary_suggestions": {"type": "array", "items": {"type": "string"}},
        "argument_weaknesses": {"type": "array", "items": {"type": "string"}},
        "overall_comment": {"type": "string"},
        "next_exercise": {"type": "string"},
    },
    "required": [
        "task_band", "coherence_band", "lexical_band", "grammar_band", "criterion_feedback",
        "grammar_errors", "vocabulary_suggestions", "argument_weaknesses", "overall_comment", "next_exercise",
    ],
}

SPEAKING_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "fluency_band": {"type": "number"},
        "lexical_band": {"type": "number"},
        "grammar_band": {"type": "number"},
        "feedback": {"type": "array", "items": {"type": "string"}},
        "strengths": {"type": "array", "items": {"type": "string"}},
        "improvements": {"type": "array", "items": {"type": "string"}},
        "next_practice": {"type": "string"},
    },
    "required": ["fluency_band", "lexical_band", "grammar_band", "feedback", "strengths", "improvements", "next_practice"],
}

READING_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "passage_title": {"type": "string"},
        "passage": {"type": "string"},
        "questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["passage_title", "passage", "questions"],
}

REVISION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"cards": {"type": "array", "items": {"type": "string"}}},
    "required": ["cards"],
}

ORIGINAL_WRITING_PROMPTS = {
    1: "The chart below shows the percentage of households with internet access in three countries between 2000 and 2020. Summarise the information by selecting and reporting the main features, and make comparisons where relevant.",
    2: "Some people believe that universities should focus on academic subjects, while others think practical skills are more important. Discuss both views and give your own opinion.",
}

SPEAKING_PROMPTS = {
    "part1": "Let's talk about where you live. What do you like most about your neighbourhood?",
    "part2": "Describe a skill you learned recently. You should say what it was, how you learned it, why you chose it, and explain how it changed what you can do. (Speak for 1-2 minutes.)",
    "part3": "Do you think practical skills are valued enough in education? Why or why not?",
}


def _config(conn: sqlite3.Connection, project_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM project_frameworks WHERE project_id = ? AND framework = 'ielts'", (project_id,)
    ).fetchone()
    if not row:
        raise IeltsError("This project is not an IELTS project")
    return row


def create_ielts_project(
    conn: sqlite3.Connection,
    *,
    name: str = "IELTS Academic",
    target_overall: float = 7.0,
    target_bands: dict[str, float] | None = None,
    test_date: str | None = None,
    weekly_hours: float = 6,
    current_ability: str = "",
    previous_results: list[dict[str, Any]] | None = None,
    intensity: str = "balanced",
) -> dict[str, Any]:
    if not 0 <= target_overall <= 9:
        raise IeltsError("Target band must be between 0 and 9")
    if test_date:
        date.fromisoformat(test_date)
    if intensity not in {"light", "balanced", "intensive"}:
        intensity = "balanced"
    objective = (
        f"Achieve IELTS Academic overall band {target_overall:g}"
        + (f" by {test_date}" if test_date else "")
        + ": Listening, Reading, Writing Task 1 and 2, Speaking, grammar, vocabulary and exam strategy."
    )
    project_row = project.create_project(
        conn, name=name[:200], objective=objective,
        start_level="Baseline pending diagnostic", target_level=f"IELTS Band {target_overall:g}",
        deadline=test_date, weekly_minutes=int(weekly_hours * 60),
    )
    config = {
        "target_overall": target_overall,
        "target_bands": target_bands or {},
        "test_date": test_date,
        "weekly_hours": weekly_hours,
        "current_ability": current_ability,
        "previous_results": previous_results or [],
        "intensity": intensity,
        "note": "Self-declared information. The baseline comes from the diagnostic, not from these fields.",
    }
    stamp = now_iso()
    conn.execute(
        "INSERT INTO project_frameworks(project_id, framework, config, baseline, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?)",
        (project_row["id"], "ielts", json_dumps(config), "{}", stamp, stamp),
    )
    conn.commit()
    path = mastery.create_from_outline(
        conn, project_row["id"], title="IELTS Academic Mastery Path",
        objective=f"IELTS Academic mastery path for band {target_overall:g}", nodes=BLUEPRINT,
    )
    memory.add_memory(
        conn, project_id=project_row["id"], layer="project",
        content=f"IELTS Academic project created. Target overall band {target_overall:g}. Baseline pending diagnostic.",
        importance=0.9, source="ielts",
    )
    return {"project": project_row, "config": config, "mastery_path": path}


def get_ielts(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    framework = _config(conn, project_id)
    proj = project.get_project(conn, project_id)
    path_row = conn.execute(
        "SELECT id FROM mastery_paths WHERE project_id = ? AND title LIKE 'IELTS%' ORDER BY id DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    path = mastery.get_path(conn, path_row["id"]) if path_row else None
    attempts = conn.execute(
        "SELECT id, kind, prompt, scores, created_at FROM framework_attempts WHERE project_id = ? AND framework = 'ielts' ORDER BY id DESC LIMIT 50",
        (project_id,),
    ).fetchall()
    question_stats = question_bank.stats(conn, project_id)
    cards = conn.execute(
        "SELECT COUNT(*) AS total, SUM(datetime(due) <= datetime(?)) AS due FROM flashcards WHERE project_id = ?",
        (now_iso(), project_id),
    ).fetchone()
    return {
        "project": proj,
        "config": json_loads(framework["config"], {}),
        "baseline": json_loads(framework["baseline"], {}),
        "mastery_path": path,
        "attempts": [
            {**dict(row), "scores": json_loads(row["scores"], {})} for row in attempts
        ],
        "question_stats": question_stats,
        "flashcards": {"total": cards["total"] or 0, "due": cards["due"] or 0},
        "disclaimer": (
            "All bands shown are AI-estimated feedback from a local model against public IELTS criteria. "
            "They are not official IELTS scores."
        ),
    }


def record_baseline(conn: sqlite3.Connection, project_id: int, diagnostic_run_id: int) -> dict[str, Any]:
    from . import diagnostic as diagnostic_service

    run = diagnostic_service.get_run(conn, diagnostic_run_id)
    if run["project_id"] != project_id:
        raise IeltsError("That diagnostic belongs to another project")
    baseline = {
        "diagnostic_run_id": diagnostic_run_id,
        "scores": run["scores"],
        "summary": run["summary"],
        "weaknesses": run["weaknesses"],
        "strengths": run["strengths"],
        "recorded_at": now_iso(),
        "source": "diagnostic",
    }
    conn.execute(
        "UPDATE project_frameworks SET baseline = ?, updated_at = ? WHERE project_id = ? AND framework = 'ielts'",
        (json_dumps(baseline), now_iso(), project_id),
    )
    conn.commit()
    return baseline


def _clamp_band(value: Any) -> float | None:
    try:
        band = float(value)
    except (TypeError, ValueError):
        return None
    if band != band:  # NaN
        return None
    band = max(0.0, min(9.0, band))
    return round(band * 2) / 2


def _estimate_overall(bands: list[float | None]) -> float | None:
    valid = [band for band in bands if band is not None]
    if len(valid) < 2:
        return None
    return round((sum(valid) / len(valid)) * 2) / 2


def evaluate_writing(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    task_type: int,
    prompt: str,
    essay: str,
    reasoning: str | None = None,
) -> dict[str, Any]:
    _config(conn, project_id)
    if task_type not in (1, 2):
        raise IeltsError("Task type must be 1 or 2")
    essay = (essay or "").strip()
    words = len(essay.split())
    minimum = 150 if task_type == 1 else 250
    if words < 40:
        raise IeltsError("Write at least 40 words so there is something to assess")
    proj = project.get_project(conn, project_id)
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=prompt, limit=4)
    criteria = (
        "Task Achievement, Coherence and Cohesion, Lexical Resource, Grammatical Range and Accuracy"
        if task_type == 1 else
        "Task Response, Coherence and Cohesion, Lexical Resource, Grammatical Range and Accuracy"
    )
    result = llm.chat_json(
        conn,
        "\n\n".join(part for part in [
            f"IELTS Academic Writing Task {task_type} ({proj['name']}).",
            f"Task prompt:\n{prompt}",
            f"Learner essay ({words} words, minimum {minimum}):\n{essay}",
            memory_context,
            f"Assess each criterion separately: {criteria}.",
            "Give an estimated band (0-9, half bands) per criterion, with a short quote from the essay as evidence "
            "and one concrete improvement. Identify grammar errors as 'original || corrected || reason'. "
            "Suggest vocabulary upgrades. Point out argument weaknesses. Do NOT rewrite the essay. "
            "End with one next exercise.",
            "Return JSON matching the schema. Bands must be numbers, never percentages.",
        ] if part),
        system=(
            "You are an experienced IELTS writing teacher giving AI-estimated practice feedback. "
            "You are strict, evidence-based and never claim to be an official examiner. "
            "You reward clear argument over fancy words."
        ),
        schema=WRITING_SCHEMA, temperature=0.2, num_predict=3000, reasoning=reasoning,
    )
    bands = {
        "task": _clamp_band(result.get("task_band")),
        "coherence": _clamp_band(result.get("coherence_band")),
        "lexical": _clamp_band(result.get("lexical_band")),
        "grammar": _clamp_band(result.get("grammar_band")),
    }
    overall = _estimate_overall(list(bands.values()))
    grammar_errors = []
    for raw in (result.get("grammar_errors") or [])[:20]:
        original, _, rest = str(raw).partition("||")
        corrected, _, reason = rest.partition("||")
        grammar_errors.append({
            "original": original.strip()[:500], "corrected": corrected.strip()[:500], "reason": reason.strip()[:500],
        })
    feedback = {
        "criterion_feedback": [str(item)[:1200] for item in (result.get("criterion_feedback") or [])][:8],
        "grammar_errors": grammar_errors,
        "vocabulary_suggestions": [str(item)[:500] for item in (result.get("vocabulary_suggestions") or [])][:12],
        "argument_weaknesses": [str(item)[:800] for item in (result.get("argument_weaknesses") or [])][:8],
        "overall_comment": str(result.get("overall_comment") or "")[:3000],
        "next_exercise": str(result.get("next_exercise") or "")[:1500],
        "official": False,
        "disclaimer": "AI-estimated practice feedback, not an official IELTS examiner assessment.",
        "word_count": words,
        "under_length": words < minimum,
    }
    scores = {
        "bands": bands, "overall_estimated": overall, "official": False,
        "word_count": words, "minimum_words": minimum,
    }
    cursor = conn.execute(
        "INSERT INTO framework_attempts(project_id, framework, kind, prompt, response, scores, feedback, created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (
            project_id, "ielts", f"writing_task{task_type}", prompt[:8000], essay[:30000],
            json_dumps(scores), json_dumps(feedback), now_iso(),
        ),
    )
    conn.commit()
    cards = []
    for error in grammar_errors[:5]:
        if not error["original"] or not error["corrected"]:
            continue
        cards.append(flashcards.create_card(
            conn, project_id=project_id,
            front=f"Correct this: {error['original']}",
            back=f"{error['corrected']}\n\n{error['reason']}",
            card_type="grammar", source="ielts", tags=["ielts", "writing", f"task{task_type}"],
        ))
    if grammar_errors or feedback["argument_weaknesses"]:
        from . import mistakes

        mistakes.record_mistake(
            conn, project_id=project_id, task=f"IELTS Writing Task {task_type}: {prompt[:500]}",
            learner_answer=essay[:2000],
            correct_explanation="; ".join(
                f"{error['original']} → {error['corrected']}" for error in grammar_errors[:4]
            ) or "; ".join(feedback["argument_weaknesses"][:3]),
            hint_level=0, error_category="procedural",
            related_concepts=["IELTS writing", f"Task {task_type}"],
            retest_question="Rewrite the weakest paragraph, keeping the band descriptors in mind.",
            source="ielts",
        )
    conn.execute(
        "INSERT INTO xp_events(project_id, kind, amount, reason, created_at) VALUES(?,?,?,?,?)",
        (project_id, "ielts_writing", 5, "IELTS writing feedback", now_iso()),
    )
    conn.commit()
    return {
        "attempt_id": int(cursor.lastrowid),
        "bands": bands,
        "overall_estimated": overall,
        "feedback": feedback,
        "flashcards_created": cards,
        "disclaimer": feedback["disclaimer"],
    }


def evaluate_speaking(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    part: int,
    prompt: str,
    transcript: str,
    audio_document_id: int | None = None,
    reasoning: str | None = None,
) -> dict[str, Any]:
    _config(conn, project_id)
    transcript = (transcript or "").strip()
    if len(transcript.split()) < 15:
        raise IeltsError("Write at least 15 words (or paste your spoken transcript)")
    if part not in (1, 2, 3):
        raise IeltsError("Speaking part must be 1, 2 or 3")
    result = llm.chat_json(
        conn,
        f"IELTS Speaking Part {part}\nCue/question: {prompt}\nLearner transcript:\n{transcript}\n\n"
        "Assess Fluency and Coherence, Lexical Resource, Grammatical Range and Accuracy as AI-estimated bands "
        "(0-9, half bands) with evidence and improvements. Pronunciation is NOT assessable from text: say so "
        "and do not give a pronunciation band. Keep it strict but encouraging. Return JSON.",
        system="You are an IELTS speaking teacher. You never pretend text can show pronunciation.",
        schema=SPEAKING_SCHEMA, temperature=0.3, num_predict=1500, reasoning=reasoning,
    )
    bands = {
        "fluency": _clamp_band(result.get("fluency_band")),
        "lexical": _clamp_band(result.get("lexical_band")),
        "grammar": _clamp_band(result.get("grammar_band")),
        "pronunciation": None,
    }
    feedback = {
        "feedback": [str(item)[:1000] for item in (result.get("feedback") or [])][:8],
        "strengths": [str(item)[:500] for item in (result.get("strengths") or [])][:6],
        "improvements": [str(item)[:500] for item in (result.get("improvements") or [])][:8],
        "next_practice": str(result.get("next_practice") or "")[:1000],
        "pronunciation_note": "Pronunciation cannot be assessed from text alone.",
        "audio_attached": bool(audio_document_id),
        "official": False,
    }
    scores = {"bands": bands, "overall_estimated": _estimate_overall(list(bands.values())), "official": False}
    cursor = conn.execute(
        "INSERT INTO framework_attempts(project_id, framework, kind, prompt, response, scores, feedback, created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (project_id, "ielts", f"speaking_part{part}", prompt[:4000], transcript[:20000],
         json_dumps(scores), json_dumps(feedback), now_iso()),
    )
    conn.commit()
    return {
        "attempt_id": int(cursor.lastrowid), "bands": bands,
        "overall_estimated": scores["overall_estimated"], "feedback": feedback,
        "disclaimer": "AI-estimated practice feedback. Pronunciation was not assessed.",
    }


def generate_reading(
    conn: sqlite3.Connection, project_id: int, *, difficulty: str = "medium", topic: str = "",
    reasoning: str | None = None,
) -> dict[str, Any]:
    _config(conn, project_id)
    data = llm.chat_json(
        conn,
        f"Write an original IELTS Academic Reading passage ({difficulty})"
        + (f" about {topic}" if topic else " on an academic general-interest topic") +
        ", 350-500 words, with 5 questions of mixed types (True/False/Not Given, multiple choice, matching "
        "headings, sentence completion). questions: each string is "
        "'type | question | options separated by ; | correct answer | explanation | skill'. "
        "The passage must contain the evidence for every answer. Return JSON.",
        system="You write original IELTS-style reading practice. Never copy a real IELTS passage.",
        schema=READING_SCHEMA, temperature=0.6, num_predict=3000, reasoning=reasoning,
    )
    passage = str(data.get("passage") or "").strip()
    if not passage:
        raise llm.LLMError("The model returned an empty reading passage")
    stamp = now_iso()
    note_cursor = conn.execute(
        "INSERT INTO notes(project_id, title, content, kind, created_at, updated_at) VALUES(?,?,?,?,?,?)",
        (project_id, f"IELTS Reading passage: {str(data.get('passage_title') or 'Practice')[:150]}",
         passage, "reading_passage", stamp, stamp),
    )
    note_id = int(note_cursor.lastrowid)
    conn.commit()
    created = []
    for raw in (data.get("questions") or [])[:8]:
        parts = [part.strip() for part in str(raw).split("|")]
        if len(parts) < 4:
            continue
        question_type, question, options = parts[0], parts[1], parts[2]
        reference = parts[3]
        explanation = parts[4] if len(parts) > 4 else ""
        skill = parts[5] if len(parts) > 5 else question_type
        question_text = question + (f"\n\nOptions: {options}" if options else "")
        row, _ = question_bank.create_question(
            conn, project_id=project_id, question=question_text, question_type="reading_comprehension",
            difficulty=difficulty, subject="IELTS", topic="Reading",
            reference_answer=reference,
            explanation=f"[Passage note #{note_id}] {explanation}",
            tags=["ielts", "reading", skill],
            source_kind="ielts_reading", source_id=note_id,
        )
        created.append(row)
    return {"note_id": note_id, "title": str(data.get("passage_title") or ""), "passage": passage, "questions": created}


def generate_listening(
    conn: sqlite3.Connection, project_id: int, *, transcript: str, question_count: int = 5,
    audio_document_id: int | None = None, reasoning: str | None = None,
) -> dict[str, Any]:
    _config(conn, project_id)
    transcript = (transcript or "").strip()
    if len(transcript.split()) < 40:
        raise IeltsError("Paste at least 40 words of transcript for question generation")
    data = llm.chat_json(
        conn,
        f"Transcript:\n{transcript[:8000]}\n\n"
        f"Write {max(1, min(question_count, 10))} IELTS Listening-style questions from this transcript "
        "(form completion, multiple choice, matching, short answer). "
        "questions: each string is 'type | question | options separated by ; | correct answer | explanation | skill'. "
        "All answers must be findable in the transcript. Return JSON matching the reading schema "
        "(use passage_title and passage for a short instruction, questions for the items).",
        system="You write IELTS-style listening questions strictly from the supplied transcript.",
        schema=READING_SCHEMA, temperature=0.4, num_predict=2200, reasoning=reasoning,
    )
    stamp = now_iso()
    note = conn.execute(
        "INSERT INTO notes(project_id, document_id, title, content, kind, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
        (project_id, audio_document_id, "IELTS Listening transcript", transcript[:30000], "listening_transcript", stamp, stamp),
    )
    note_id = int(note.lastrowid)
    conn.commit()
    created = []
    for raw in (data.get("questions") or [])[:10]:
        parts = [part.strip() for part in str(raw).split("|")]
        if len(parts) < 4:
            continue
        question_text = parts[1] + (f"\n\nOptions: {parts[2]}" if len(parts) > 2 and parts[2] else "")
        row, _ = question_bank.create_question(
            conn, project_id=project_id, question=question_text, question_type="listening",
            difficulty="medium", subject="IELTS", topic="Listening",
            reference_answer=parts[3],
            explanation=f"[Transcript note #{note_id}] {parts[4] if len(parts) > 4 else ''}",
            tags=["ielts", "listening"], source_kind="ielts_listening", source_id=note_id,
        )
        created.append(row)
    return {
        "note_id": note_id, "audio_document_id": audio_document_id, "questions": created,
        "speech_note": "Audio playback is supported. Local speech recognition is not configured, so transcript analysis is used.",
    }


def generate_revisions(conn: sqlite3.Connection, project_id: int, count: int = 8, reasoning: str | None = None) -> list[dict[str, Any]]:
    _config(conn, project_id)
    attempts = conn.execute(
        "SELECT kind, scores, feedback FROM framework_attempts WHERE project_id = ? ORDER BY id DESC LIMIT 8",
        (project_id,),
    ).fetchall()
    mistakes = conn.execute(
        "SELECT task, correct_explanation, error_category FROM mistakes WHERE project_id = ? AND resolved = 0 ORDER BY id DESC LIMIT 8",
        (project_id,),
    ).fetchall()
    weak_questions = conn.execute(
        "SELECT q.question, q.reference_answer, a.feedback FROM question_attempts a JOIN questions q ON q.id = a.question_id "
        "WHERE a.project_id = ? AND a.score < 0.6 ORDER BY a.id DESC LIMIT 8", (project_id,),
    ).fetchall()
    if not attempts and not mistakes and not weak_questions:
        raise IeltsError("Not enough evidence yet. Practise or record a mistake first.")
    material = "\n".join(
        [f"Writing/speaking attempt: {row['kind']} scores={row['scores']} feedback={row['feedback'][:300]}" for row in attempts]
        + [f"Mistake ({row['error_category']}): {row['task'][:200]} -> {row['correct_explanation'][:200]}" for row in mistakes]
        + [f"Wrong question: {row['question'][:200]} answer={row['reference_answer'][:120]} feedback={row['feedback'][:150]}" for row in weak_questions]
    )
    data = llm.chat_json(
        conn,
        f"Evidence from one IELTS learner:\n{material[:8000]}\n\n"
        f"Write up to {max(1, min(count, 12))} revision flashcards targeting grammar errors, vocabulary, repeated "
        "writing problems, speaking weaknesses, reading and listening errors. Each string: "
        "'front || back || skill'. Be specific and short. Return JSON.",
        system="You turn IELTS practice evidence into focused revision cards. Prefer recurring weaknesses.",
        schema=REVISION_SCHEMA, temperature=0.4, num_predict=1600, reasoning=reasoning,
    )
    created = []
    for raw in (data.get("cards") or [])[:count]:
        parts = [part.strip() for part in str(raw).split("||")]
        if len(parts) < 2:
            continue
        skill = parts[2] if len(parts) > 2 else "general"
        created.append(flashcards.create_card(
            conn, project_id=project_id, front=parts[0], back=parts[1],
            card_type="ielts_revision", source="ielts", tags=["ielts", "revision", skill],
        ))
    return created


def weekly_plan(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    framework = _config(conn, project_id)
    config = json_loads(framework["config"], {})
    baseline = json_loads(framework["baseline"], {})
    weekly_hours = float(config.get("weekly_hours") or 6)
    total_minutes = int(weekly_hours * 60)
    test_date = config.get("test_date")
    weeks_left = None
    if test_date:
        weeks_left = max(0, ((date.fromisoformat(test_date) - date.today()).days) // 7)

    # Raw signals (no percentage-to-band conversion).
    reading = conn.execute(
        "SELECT COUNT(*) AS n, AVG(score) AS s FROM question_attempts a JOIN questions q ON q.id = a.question_id "
        "WHERE a.project_id = ? AND q.topic = 'Reading'", (project_id,),
    ).fetchone()
    listening = conn.execute(
        "SELECT COUNT(*) AS n, AVG(score) AS s FROM question_attempts a JOIN questions q ON q.id = a.question_id "
        "WHERE a.project_id = ? AND q.topic = 'Listening'", (project_id,),
    ).fetchone()
    writing = conn.execute(
        "SELECT scores FROM framework_attempts WHERE project_id = ? AND kind LIKE 'writing%' ORDER BY id DESC LIMIT 4",
        (project_id,),
    ).fetchall()
    speaking = conn.execute(
        "SELECT scores FROM framework_attempts WHERE project_id = ? AND kind LIKE 'speaking%' ORDER BY id DESC LIMIT 4",
        (project_id,),
    ).fetchall()
    writing_bands = [json_loads(row["scores"], {}).get("overall_estimated") for row in writing]
    writing_bands = [band for band in writing_bands if band is not None]
    speaking_bands = [json_loads(row["scores"], {}).get("overall_estimated") for row in speaking]
    speaking_bands = [band for band in speaking_bands if band is not None]
    target = float(config.get("target_overall") or 7)

    def band_gap(bands: list[float]) -> float:
        return max(0.0, target - (sum(bands) / len(bands))) if bands else 1.0

    def accuracy_gap(row) -> float:
        if not row["n"]:
            return 1.0
        return max(0.0, 1.0 - float(row["s"] or 0))

    weights = {
        "Listening": 0.5 + accuracy_gap(listening),
        "Reading": 0.5 + accuracy_gap(reading),
        "Writing": 0.5 + band_gap(writing_bands),
        "Speaking": 0.5 + band_gap(speaking_bands),
    }
    total_weight = sum(weights.values())
    reserve_review = int(total_minutes * 0.20)
    reserve_mock = int(total_minutes * 0.10) if (weeks_left is None or weeks_left <= 8) else 0
    practice_minutes = max(0, total_minutes - reserve_review - reserve_mock)
    floor_share = 0.15
    raw_shares = {skill: weight / total_weight for skill, weight in weights.items()}
    adjusted = {skill: floor_share + (1 - 4 * floor_share) * share for skill, share in raw_shares.items()}
    allocation = {skill: int(practice_minutes * share) for skill, share in adjusted.items()}
    reasons = {
        "Listening": f"{listening['n'] or 0} graded answers, average {round(float(listening['s'] or 0) * 100)}%" if listening["n"] else "No listening evidence yet: needs baseline practice.",
        "Reading": f"{reading['n'] or 0} graded answers, average {round(float(reading['s'] or 0) * 100)}%" if reading["n"] else "No reading evidence yet: needs baseline practice.",
        "Writing": f"Recent estimated writing band {round(sum(writing_bands) / len(writing_bands), 1)}" if writing_bands else "No graded writing yet.",
        "Speaking": f"Recent estimated speaking band {round(sum(speaking_bands) / len(speaking_bands), 1)}" if speaking_bands else "No speaking evidence yet.",
    }
    due = conn.execute(
        "SELECT COUNT(*) FROM flashcards WHERE project_id = ? AND datetime(due) <= datetime(?)", (project_id, now_iso())
    ).fetchone()[0]
    mock_every = "weekly" if weeks_left is not None and weeks_left <= 4 else ("every 2 weeks" if weeks_left is not None and weeks_left <= 8 else "monthly")
    return {
        "week_starting": date.today().isoformat(),
        "total_minutes": total_minutes,
        "weeks_until_test": weeks_left,
        "allocation": [
            {"skill": skill, "minutes": minutes, "reason": reasons[skill]} for skill, minutes in allocation.items()
        ],
        "review": {"minutes": reserve_review, "due_cards": due,
                   "reason": f"{due} card(s) are due; spaced review protects earlier gains."},
        "mock": {"minutes": reserve_mock, "cadence": mock_every,
                 "reason": f"{weeks_left} week(s) left before the test date." if weeks_left is not None else "No test date set."},
        "principles": [
            "Weak areas get more time, but every skill keeps at least 15% of practice time.",
            "No band is derived from an accuracy percentage.",
        ],
    }


def start_mock(conn: sqlite3.Connection, project_id: int, minutes: int = 170) -> dict[str, Any]:
    _config(conn, project_id)
    reading = question_bank.list_questions(conn, project_id, subject="IELTS", topic="Reading", limit=8)
    listening = question_bank.list_questions(conn, project_id, subject="IELTS", topic="Listening", limit=4)
    plan = {
        "minutes": minutes,
        "reading": [{"id": q["id"], "question": q["question"]} for q in reading],
        "listening": [{"id": q["id"], "question": q["question"]} for q in listening],
        "writing_task1": ORIGINAL_WRITING_PROMPTS[1],
        "writing_task2": ORIGINAL_WRITING_PROMPTS[2],
        "speaking": SPEAKING_PROMPTS,
        "note": "This is a timed practice structure, not an official IELTS test.",
    }
    cursor = conn.execute(
        "INSERT INTO framework_attempts(project_id, framework, kind, prompt, scores, feedback, created_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (project_id, "ielts", "mock", "Timed mock examination", json_dumps(plan), "{}", now_iso()),
    )
    conn.commit()
    return {"attempt_id": int(cursor.lastrowid), "plan": plan}


def submit_mock(
    conn: sqlite3.Connection, attempt_id: int, payload: dict[str, Any]
) -> dict[str, Any]:
    attempt = conn.execute("SELECT * FROM framework_attempts WHERE id = ?", (attempt_id,)).fetchone()
    if not attempt:
        raise NotFoundError("Mock attempt not found")
    plan = json_loads(attempt["scores"], {})
    reading_answers = payload.get("reading_answers") or []
    graded = []
    for entry in reading_answers[:20]:
        question_id = int(entry.get("question_id") or 0)
        answer = str(entry.get("answer") or "").strip()
        if not answer:
            continue
        allowed = {item["id"] for item in plan.get("reading", []) + plan.get("listening", [])}
        if question_id not in allowed:
            continue
        result = question_bank.record_attempt(conn, question_id, answer=answer)
        graded.append({"question_id": question_id, "score": result["attempt"]["score"]})
    correct = sum(1 for item in graded if item["score"] >= 0.6)
    results = {
        "reading_correct": correct,
        "reading_answered": len(graded),
        "reading_accuracy": round(correct / max(1, len(graded)), 3),
        "note": "Accuracy is reported as accuracy. It is NOT converted into an IELTS band.",
    }
    conn.execute(
        "UPDATE framework_attempts SET scores = ?, feedback = ? WHERE id = ?",
        (json_dumps({**plan, "results": results}), json_dumps({"submitted_at": now_iso(), **results}), attempt_id),
    )
    conn.commit()
    return {"attempt_id": attempt_id, "results": results}
