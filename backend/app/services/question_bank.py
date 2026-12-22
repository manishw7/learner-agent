"""Question Bank: complex questions, distinct from flashcards.

One store for questions from documents, lessons, mistakes, sessions and manual
authoring, with content-based deduplication, attempts and routing into practice
exercises, exams and FSRS review.
"""
from __future__ import annotations

from ..errors import NotFoundError

import hashlib
import re
import sqlite3
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import computation, diagnostic, llm, memory, project, retrieval

QUESTION_TYPES = (
    "multiple_choice", "true_false", "short_answer", "long_answer", "essay",
    "calculation", "coding", "reading_comprehension", "listening",
)

QUESTION_SET_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "question_type": {"type": "string", "enum": list(QUESTION_TYPES)},
                    "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
                    "topic": {"type": "string"},
                    "reference_answer": {"type": "string"},
                    "explanation": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["question", "question_type", "difficulty", "topic", "reference_answer", "explanation", "tags"],
            },
        }
    },
    "required": ["questions"],
}


class QuestionBankError(ValueError):
    pass


def fingerprint(question: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", (question or "").lower()).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _serialize(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["tags"] = json_loads(data.get("tags"), [])
    return data


def create_question(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    question: str,
    question_type: str = "short_answer",
    difficulty: str = "medium",
    subject: str = "",
    topic: str = "",
    reference_answer: str = "",
    explanation: str = "",
    tags: list[str] | None = None,
    source_kind: str = "manual",
    source_id: int | None = None,
    source_document_id: int | None = None,
) -> tuple[dict[str, Any], bool]:
    project.get_project(conn, project_id)
    question = (question or "").strip()
    if len(question) < 5:
        raise QuestionBankError("A question needs at least 5 characters")
    digest = fingerprint(question)
    existing = conn.execute(
        "SELECT * FROM questions WHERE project_id = ? AND fingerprint = ?", (project_id, digest)
    ).fetchone()
    if existing:
        return _serialize(existing), True
    kind = question_type if question_type in QUESTION_TYPES else "short_answer"
    difficulty = difficulty if difficulty in {"easy", "medium", "hard"} else "medium"
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO questions(project_id, question, question_type, difficulty, subject, topic, reference_answer, "
        "explanation, tags, source_kind, source_id, source_document_id, fingerprint, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            project_id, question, kind, difficulty, subject[:100], topic[:200],
            reference_answer[:8000], explanation[:8000],
            json_dumps([str(tag)[:80] for tag in (tags or [])][:20]),
            source_kind[:50], source_id, source_document_id, digest, stamp, stamp,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM questions WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _serialize(row), False


def list_questions(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    search: str = "",
    topic: str = "",
    subject: str = "",
    difficulty: str = "",
    question_type: str = "",
    review_status: str = "",
    source_kind: str = "",
    limit: int = 200,
    offset: int = 0,
) -> list[dict[str, Any]]:
    clauses = ["q.project_id = ?"]
    params: list[Any] = [project_id]
    if search:
        clauses.append("(q.question LIKE ? OR q.reference_answer LIKE ? OR q.tags LIKE ?)")
        like = f"%{search}%"
        params.extend([like, like, like])
    for column, value in (
        ("topic", topic), ("subject", subject), ("difficulty", difficulty),
        ("question_type", question_type), ("review_status", review_status), ("source_kind", source_kind),
    ):
        if value:
            clauses.append(f"q.{column} = ?")
            params.append(value)
    params.extend([min(limit, 1000), max(offset, 0)])
    rows = conn.execute(
        "SELECT q.*, (SELECT COUNT(*) FROM question_attempts a WHERE a.question_id = q.id) AS attempt_count, "
        "(SELECT AVG(score) FROM question_attempts a WHERE a.question_id = q.id) AS average_score, "
        "(SELECT MAX(created_at) FROM question_attempts a WHERE a.question_id = q.id) AS last_attempt_at "
        f"FROM questions q WHERE {' AND '.join(clauses)} ORDER BY q.id DESC LIMIT ? OFFSET ?",
        params,
    ).fetchall()
    result = []
    for row in rows:
        item = _serialize(row)
        item["average_score"] = round(float(item["average_score"] or 0), 3)
        result.append(item)
    return result


def get_question(conn: sqlite3.Connection, question_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
    if not row:
        raise NotFoundError("Question not found")
    data = _serialize(row)
    data["attempts"] = [
        dict(attempt) for attempt in conn.execute(
            "SELECT * FROM question_attempts WHERE question_id = ? ORDER BY id DESC LIMIT 50", (question_id,)
        ).fetchall()
    ]
    return data


def update_question(conn: sqlite3.Connection, question_id: int, fields: dict[str, Any]) -> dict[str, Any]:
    current = get_question(conn, question_id)
    allowed = {"question", "question_type", "difficulty", "subject", "topic", "reference_answer", "explanation", "tags", "review_status"}
    updates: dict[str, Any] = {}
    for key, value in fields.items():
        if key not in allowed or value is None:
            continue
        if key == "tags":
            updates[key] = json_dumps([str(tag) for tag in value][:20])
        elif key == "question_type" and value not in QUESTION_TYPES:
            continue
        elif key == "difficulty" and value not in {"easy", "medium", "hard"}:
            continue
        elif key == "review_status" and value not in {"new", "learning", "review", "mastered"}:
            continue
        elif key == "question":
            text = str(value).strip()
            if len(text) < 5:
                continue
            updates[key] = text[:8000]
            updates["fingerprint"] = fingerprint(text)
        else:
            updates[key] = str(value)[:8000]
    if updates:
        updates["updated_at"] = now_iso()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        conn.execute(f"UPDATE questions SET {assignments} WHERE id = ?", [*updates.values(), question_id])
        conn.commit()
    return get_question(conn, question_id)


def delete_question(conn: sqlite3.Connection, question_id: int) -> bool:
    cursor = conn.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    conn.commit()
    return cursor.rowcount > 0


def _review_status(attempts: list[sqlite3.Row]) -> str:
    if not attempts:
        return "new"
    recent = [float(attempt["score"]) for attempt in attempts[:2]]
    if len(recent) >= 2 and all(score >= 0.7 for score in recent):
        return "mastered"
    return "review" if recent[0] >= 0.7 else "learning"


def record_attempt(
    conn: sqlite3.Connection,
    question_id: int,
    *,
    answer: str,
    confidence: float | None = None,
    hint_level: int = 0,
) -> dict[str, Any]:
    question = get_question(conn, question_id)
    answer = (answer or "").strip()
    if not answer:
        raise QuestionBankError("Answer cannot be empty")
    hint_level = max(0, min(4, int(hint_level)))
    feedback = ""
    score = 0.0
    numeric_expected = computation.extract_number(question["reference_answer"])
    numeric_answer = computation.extract_number(answer)
    if numeric_expected is not None and numeric_answer is not None:
        check = computation.check_numeric(answer, numeric_expected, 0.01)
        score = 1.0 if check["correct"] else 0.0
        feedback = (
            "Numeric answer matches the reference value."
            if check["correct"] else
            f"The reference value is {numeric_expected}; your answer was read as {check.get('found')}."
        )
    else:
        try:
            data = llm.chat_json(
                conn,
                f"Question:\n{question['question']}\n\nReference answer:\n{question['reference_answer']}\n\n"
                f"Explanation:\n{question['explanation']}\n\nLearner answer:\n{answer}\n\n"
                f"Hint level used: {hint_level}\n"
                "Grade strictly. score 0..1 in 0.1 steps. Give 2-4 sentences of feedback naming what is right, "
                "what is wrong and what to do next. Return JSON with keys score (number), feedback (string).",
                system="You are a strict, fair examiner. Reward correct reasoning, not confidence or length.",
                schema={
                    "type": "object",
                    "properties": {"score": {"type": "number"}, "feedback": {"type": "string"}},
                    "required": ["score", "feedback"],
                },
                temperature=0.2,
                num_predict=600,
            )
            score = max(0.0, min(1.0, float(data.get("score") or 0)))
            feedback = str(data.get("feedback") or "")[:3000]
        except (llm.LLMError, llm.OllamaError):
            similarity = diagnostic.similarity(question["reference_answer"], answer)
            score = round(min(0.8, similarity), 3)
            feedback = (
                f"The local model is unavailable, so this is a deterministic text-overlap estimate "
                f"({int(similarity * 100)}%). Treat it as a rough signal, not a real grade."
            )
    correctness = 1 if score >= 0.6 else 0
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO question_attempts(question_id, project_id, answer, score, correctness, confidence, feedback, hint_level, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (question_id, question["project_id"], answer[:8000], score, correctness, confidence, feedback, hint_level, stamp),
    )
    attempts = conn.execute(
        "SELECT score FROM question_attempts WHERE question_id = ? ORDER BY id DESC LIMIT 5", (question_id,)
    ).fetchall()
    status = _review_status(attempts)
    conn.execute("UPDATE questions SET review_status = ?, updated_at = ? WHERE id = ?", (status, stamp, question_id))
    conn.commit()
    return {
        "attempt": dict(conn.execute("SELECT * FROM question_attempts WHERE id = ?", (cursor.lastrowid,)).fetchone()),
        "review_status": status,
    }


def to_exercise(conn: sqlite3.Connection, question_id: int, kind: str = "quiz") -> dict[str, Any]:
    question = get_question(conn, question_id)
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO exercises(project_id, kind, difficulty, prompt, expected_answer, rubric, verification, source, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (
            question["project_id"], kind[:40], question["difficulty"], question["question"],
            question["reference_answer"], question["explanation"],
            json_dumps({"type": "none", "question_bank_id": question_id, "concepts": question["tags"]}),
            "question_bank", stamp,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM exercises WHERE id = ?", (cursor.lastrowid,)).fetchone()
    result = dict(row)
    result.pop("expected_answer", None)
    result.pop("rubric", None)
    return result


def to_flashcard(conn: sqlite3.Connection, question_id: int) -> dict[str, Any]:
    from . import flashcards

    question = get_question(conn, question_id)
    back = question["reference_answer"] or question["explanation"] or "No reference answer recorded."
    if question["explanation"] and question["explanation"] != back:
        back += f"\n\n{question['explanation']}"
    return flashcards.create_card(
        conn, project_id=question["project_id"], front=question["question"], back=back,
        card_type="question", source="question_bank", source_id=question_id,
        tags=[*question["tags"], "question-bank"],
    )


def _save_generated(conn: sqlite3.Connection, project_id: int, data: dict[str, Any], source_kind: str, source_id: int | None = None, document_id: int | None = None) -> list[dict[str, Any]]:
    saved = []
    for item in (data.get("questions") or [])[:12]:
        if not str(item.get("question") or "").strip():
            continue
        question, duplicate = create_question(
            conn, project_id=project_id,
            question=str(item["question"]),
            question_type=str(item.get("question_type") or "short_answer"),
            difficulty=str(item.get("difficulty") or "medium"),
            topic=str(item.get("topic") or ""),
            reference_answer=str(item.get("reference_answer") or ""),
            explanation=str(item.get("explanation") or ""),
            tags=[str(tag) for tag in (item.get("tags") or [])],
            source_kind=source_kind, source_id=source_id, source_document_id=document_id,
        )
        saved.append({**question, "duplicate": duplicate})
    return saved


def generate_from_topic(conn: sqlite3.Connection, project_id: int, topic: str, count: int = 5, difficulty: str = "medium") -> list[dict[str, Any]]:
    proj = project.get_project(conn, project_id)
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=topic, limit=5)
    library_context = retrieval.context_for_prompt(conn, project_id=project_id, query=topic, limit=3, max_chars=2500)
    prompt = "\n\n".join(part for part in [
        project.snapshot_for_prompt(conn, project_id),
        memory_context,
        library_context,
        f"Write {max(1, min(count, 10))} original, non-trivial questions about: {topic or proj['objective']}.",
        f"Target difficulty: {difficulty}. Mix types where sensible. Every question needs a reference answer "
        "and a short explanation. Do not number the questions. Return JSON matching the schema.",
    ] if part)
    data = llm.chat_json(
        conn, prompt,
        system="You are an exam writer. Questions must be answerable from the prompt alone and must not leak their answer.",
        schema=QUESTION_SET_SCHEMA, temperature=0.6, num_predict=2400,
    )
    return _save_generated(conn, project_id, data, "ai")


def generate_from_lesson(conn: sqlite3.Connection, project_id: int, lesson_id: int, count: int = 4) -> list[dict[str, Any]]:
    lesson = conn.execute(
        "SELECT * FROM lessons WHERE id = ? AND project_id = ?", (lesson_id, project_id)
    ).fetchone()
    if not lesson:
        raise QuestionBankError("Lesson not found in this project")
    content = (lesson["content"] or lesson["summary"] or lesson["title"])[:6000]
    data = llm.chat_json(
        conn,
        f"Lesson: {lesson['title']}\n\n{content}\n\n"
        f"Write {max(1, min(count, 8))} questions that test understanding of this lesson, from recall to "
        "application. Include reference answers and explanations. Return JSON matching the schema.",
        system="You write questions grounded strictly in the supplied lesson.",
        schema=QUESTION_SET_SCHEMA, temperature=0.5, num_predict=2200,
    )
    return _save_generated(conn, project_id, data, "lesson", lesson_id)


def generate_from_document(conn: sqlite3.Connection, project_id: int, document_id: int, topic: str = "", count: int = 5) -> list[dict[str, Any]]:
    document = conn.execute(
        "SELECT id, title FROM documents WHERE id = ? AND project_id = ?", (document_id, project_id)
    ).fetchone()
    if not document:
        raise QuestionBankError("Document not found in this project")
    query = topic or document["title"]
    chunks = retrieval.search_chunks(conn, project_id=project_id, query=query, limit=6)
    chunks = [chunk for chunk in chunks if chunk["document_id"] == document_id] or conn.execute(
        "SELECT id, content, page, section FROM chunks WHERE document_id = ? ORDER BY order_index LIMIT 6",
        (document_id,),
    ).fetchall()
    if not chunks:
        raise QuestionBankError("No extracted text in this document")
    excerpts = []
    for chunk in chunks:
        page = chunk["page"] if "page" in chunk.keys() else None
        section = chunk["section"] if "section" in chunk.keys() else None
        location = f"p.{page}" if page else (section or "section unknown")
        excerpts.append(f"[{document['title']}, {location}]\n{chunk['content'][:1200]}")
    data = llm.chat_json(
        conn,
        "Source excerpts (use only these; never invent citations):\n\n" + "\n\n".join(excerpts) +
        f"\n\nWrite {max(1, min(count, 8))} questions answerable from these excerpts. Put the exact citation "
        "at the start of each explanation, like [Title, p.N]. Return JSON matching the schema.",
        system="You turn source material into fair questions. Every explanation must be traceable to the excerpts.",
        schema=QUESTION_SET_SCHEMA, temperature=0.4, num_predict=2400,
    )
    return _save_generated(conn, project_id, data, "document", document_id, document_id)


def from_mistake(conn: sqlite3.Connection, project_id: int, mistake_id: int) -> dict[str, Any]:
    from . import mistakes

    mistake = mistakes.get_mistake(conn, mistake_id)
    if not mistake or mistake["project_id"] != project_id:
        raise QuestionBankError("Mistake not found in this project")
    question, _ = create_question(
        conn, project_id=project_id,
        question=mistake["retest_question"] or f"Reattempt: {mistake['task']}",
        question_type="short_answer", difficulty="medium",
        topic=mistake["error_category"],
        reference_answer=mistake["correct_explanation"],
        explanation=f"From mistake #{mistake_id}: {mistake['task'][:500]}",
        tags=mistake["related_concepts"], source_kind="mistake", source_id=mistake_id,
    )
    return question


def generate_from_session(conn: sqlite3.Connection, project_id: int, session_id: int, count: int = 4) -> list[dict[str, Any]]:
    session = conn.execute(
        "SELECT * FROM sessions WHERE id = ? AND project_id = ?", (session_id, project_id)
    ).fetchone()
    if not session:
        raise QuestionBankError("Session not found in this project")
    messages = conn.execute(
        "SELECT role, content FROM messages WHERE session_id = ? AND role IN ('user','assistant') ORDER BY id LIMIT 30",
        (session_id,),
    ).fetchall()
    if not messages:
        raise QuestionBankError("This session has no messages")
    transcript = "\n".join(f"{row['role'].upper()}: {row['content'][:900]}" for row in messages)[-7000:]
    data = llm.chat_json(
        conn,
        f"Session transcript:\n{transcript}\n\n"
        f"Extract {max(1, min(count, 8))} questions worth revisiting from this session, with reference answers "
        "and explanations. If the session contains unresolved confusion, make a question that targets it. "
        "Return JSON matching the schema.",
        system="You turn tutoring sessions into reusable questions. Do not invent content the session did not cover.",
        schema=QUESTION_SET_SCHEMA, temperature=0.4, num_predict=2000,
    )
    return _save_generated(conn, project_id, data, "session", session_id)


def stats(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    row = conn.execute(
        "SELECT COUNT(*) AS total, SUM(review_status = 'mastered') AS mastered, "
        "SUM(review_status = 'learning') AS learning, SUM(review_status = 'new') AS new, "
        "SUM(source_kind = 'ai') AS ai_generated FROM questions WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    return {key: row[key] or 0 for key in row.keys()}


__all__ = [
    "QUESTION_TYPES", "QuestionBankError", "create_question", "delete_question",
    "from_mistake", "generate_from_document", "generate_from_lesson", "generate_from_session",
    "generate_from_topic", "get_question", "list_questions", "record_attempt", "stats",
    "to_exercise", "to_flashcard", "update_question",
]
