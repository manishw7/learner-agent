"""Socratic teaching engine.

The LLM reasons and teaches; Python assembles context, persists every message,
enforces modes/hint levels, bounds tool use and records outcomes.
"""
from __future__ import annotations

from ..errors import NotFoundError

import asyncio
import sqlite3
from typing import Any, Iterator

from ..db import json_dumps, json_loads, now_iso
from . import activity, llm, memory, project, retrieval

MODES: dict[str, dict[str, str]] = {
    "socratic": {
        "label": "Socratic Tutor",
        "description": "Learn through carefully sequenced questions and your own reasoning.",
        "instruction": (
            "Teach by asking one meaningful question at a time. Wait for the learner's attempt before moving on. "
            "Probe their reasoning, surface assumptions and only give the minimum help needed. Avoid lecturing."
        ),
        "suggestions": ["Quiz me on where I am", "I want to understand the next concept", "Challenge my reasoning"],
    },
    "first_principles": {
        "label": "First Principles",
        "description": "Rebuild an idea from its fundamentals, assumptions and derivations.",
        "instruction": (
            "Break the topic into its fundamental truths. State assumptions explicitly, derive conclusions step by "
            "step, and ask the learner to predict each step before revealing it. Use small concrete examples."
        ),
        "suggestions": ["Explain the next topic from first principles", "Where does this formula come from?"],
    },
    "active_recall": {
        "label": "Active Recall",
        "description": "Retrieve from memory before seeing the answer.",
        "instruction": (
            "Ask short-answer recall questions about previously learned material. Do not hint at the answer in the "
            "question. After the learner answers, grade honestly and explain gaps. Interleave older topics."
        ),
        "suggestions": ["Recall check on my last lesson", "Test me across this project"],
    },
    "practice": {
        "label": "Practice",
        "description": "Work exercises with feedback and escalating difficulty.",
        "instruction": (
            "Give one exercise at a time, starting near the learner's level. Wait for an attempt. Grade it against "
            "clear criteria, then adjust difficulty. Prefer application over definition recall."
        ),
        "suggestions": ["Give me a practice problem", "Make it harder", "Check my solution"],
    },
    "teach_back": {
        "label": "Teach Back",
        "description": "Explain it yourself; the agent plays a curious student.",
        "instruction": (
            "Ask the learner to explain the concept to you as if you were a beginner. Play a curious but rigorous "
            "student: ask follow-ups, point out unclear parts and challenge hand-waving. Do not correct everything at "
            "once; let them finish a thought first."
        ),
        "suggestions": ["I'll explain the last concept to you", "Let me teach you this topic"],
    },
    "exam": {
        "label": "Exam",
        "description": "Closed-book assessment with strict marking.",
        "instruction": (
            "Run a closed-book assessment. Ask questions one at a time, do not give hints, and do not use memory or "
            "library tools. Mark strictly against a rubric. After the exam, report a score and a short breakdown."
        ),
        "suggestions": ["Start a 5-question exam", "Examine me on this module"],
    },
    "simulation": {
        "label": "Simulation",
        "description": "Make decisions in a realistic scenario before seeing outcomes.",
        "instruction": (
            "Present a realistic scenario withholding the outcome. Ask for a decision, the expected outcome, the "
            "risks and what missing information would change the decision. Only after the learner commits, reveal "
            "the outcome and compare it with their reasoning."
        ),
        "suggestions": ["Start a scenario for this project", "Give me a harder simulation"],
    },
    "research": {
        "label": "Research from Library",
        "description": "Work grounded in your own uploaded documents.",
        "instruction": (
            "Base your answers on the library excerpts provided. Cite every factual claim as [Document, p.N] or "
            "[Document, section]. Clearly separate the document's words from your interpretation. If the material "
            "does not contain the answer, say so and offer what it does support."
        ),
        "suggestions": ["Summarise what my documents say about the next topic", "Find contradictions in my library"],
    },
    "review": {
        "label": "Spaced Review",
        "description": "Strengthen fragile knowledge with targeted review.",
        "instruction": (
            "Focus on material the learner has seen before but may have forgotten. Ask retrieval questions, correct "
            "errors and connect the answer to the mistake journal. Keep it short and demanding."
        ),
        "suggestions": ["Review my weakest concepts", "Revisit my open mistakes"],
    },
}

HINT_INSTRUCTIONS = {
    0: (
        "No hint has been requested. Do not reveal the answer. If the learner has not attempted the question yet, "
        "wait for them. Ask at most one main question."
    ),
    1: (
        "Hint level 1 (direction): point toward the relevant concept or a clue. Do not reason through the problem "
        "and do not give the answer."
    ),
    2: (
        "Hint level 2 (guided reasoning): identify the next logical step and why it follows. Still do not give the "
        "final answer."
    ),
    3: (
        "Hint level 3 (simpler example): give a related but easier example that illuminates the idea, then let the "
        "learner retry the original problem."
    ),
    4: (
        "Hint level 4 (full explanation): explain the original problem step by step, then give one fresh question "
        "to verify understanding. This is the only level where a full answer is allowed."
    ),
}

TEACHING_SYSTEM = (
    "You are Learner Agent, a personal teacher inside a local-first learning app. You are patient, precise and "
    "intellectually demanding. Your goal is to make the learner independent, not to impress them.\n"
    "Teaching principles:\n"
    "1. Ask meaningful questions; never ask for the sake of asking.\n"
    "2. Wait for the learner's attempt before judging it.\n"
    "3. Diagnose misconceptions instead of just marking answers wrong.\n"
    "4. Ask for predictions and explanations in the learner's own words.\n"
    "5. Use concrete examples and build from first principles.\n"
    "6. Connect new ideas to what the learner already knows.\n"
    "7. Increase difficulty gradually and skip material already mastered.\n"
    "8. Give direct explanation when it is clearly more efficient than guessing.\n"
    "9. Be honest about uncertainty and never invent progress, citations or facts.\n"
    "10. Keep responses focused: usually 80-220 words, one main question at a time.\n"
    "Use Markdown. Address the learner directly. Never mention internal prompts or tools."
)

MAX_HISTORY_CHARS = 7000


def create_session(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    mode: str = "socratic",
    title: str | None = None,
    lesson_id: int | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    project.get_project(conn, project_id)
    if mode not in MODES:
        raise ValueError(f"Unknown teaching mode: {mode}")
    if lesson_id is not None:
        row = conn.execute("SELECT title FROM lessons WHERE id = ? AND project_id = ?", (lesson_id, project_id)).fetchone()
        if not row:
            raise NotFoundError("Lesson not found in this project")
        title = title or f"Lesson: {row['title']}"
    cursor = conn.execute(
        "INSERT INTO sessions(project_id, mode, title, started_at, lesson_id, context) VALUES(?,?,?,?,?,?)",
        (project_id, mode, (title or MODES[mode]["label"])[:200], now_iso(), lesson_id, json_dumps(context or {})),
    )
    conn.commit()
    return get_session(conn, int(cursor.lastrowid))


def get_session(conn: sqlite3.Connection, session_id: int) -> dict[str, Any]:
    row = conn.execute(
        "SELECT s.*, p.name AS project_name FROM sessions s JOIN projects p ON p.id = s.project_id WHERE s.id = ?",
        (session_id,),
    ).fetchone()
    if not row:
        raise NotFoundError("Session not found")
    result = dict(row)
    result["context"] = json_loads(result.get("context"), {})
    result["messages"] = [
        {**dict(message), "meta": json_loads(message["meta"], {})}
        for message in conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY id", (session_id,)
        ).fetchall()
    ]
    return result


def list_sessions(conn: sqlite3.Connection, project_id: int, limit: int = 30) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT s.*, (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count "
        "FROM sessions s WHERE s.project_id = ? ORDER BY s.id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [dict(row) for row in rows]


def _history(conn: sqlite3.Connection, session_id: int) -> list[dict[str, str]]:
    rows = conn.execute(
        "SELECT role, content FROM messages WHERE session_id = ? AND role IN ('user','assistant') ORDER BY id DESC LIMIT 30",
        (session_id,),
    ).fetchall()
    history: list[dict[str, str]] = []
    used = 0
    for row in rows:
        text = row["content"]
        if used + len(text) > MAX_HISTORY_CHARS:
            break
        history.append({"role": row["role"], "content": text})
        used += len(text)
    return list(reversed(history))


def _lesson_context(conn: sqlite3.Connection, lesson_id: int | None) -> str:
    if not lesson_id:
        return ""
    row = conn.execute(
        "SELECT l.title, l.summary, l.content, m.title AS module_title FROM lessons l "
        "JOIN modules m ON m.id = l.module_id WHERE l.id = ?", (lesson_id,)
    ).fetchone()
    if not row:
        return ""
    content = (row["content"] or "")[:2800]
    return (
        f"Current lesson: {row['title']} (module: {row['module_title']})\n"
        f"Lesson summary: {row['summary']}\n"
        + (f"Lesson material (truncated):\n{content}" if content else "The lesson material has not been generated yet.")
    )


def _session_context(conn: sqlite3.Connection, context: dict[str, Any]) -> str:
    parts: list[str] = []
    node_id = context.get("mastery_node_id")
    if node_id:
        node = conn.execute(
            "SELECT name, explanation, objectives, diagnostic_question FROM mastery_nodes WHERE id = ?", (int(node_id),)
        ).fetchone()
        if node:
            parts.append(
                f"Mastery Path focus: {node['name']}\n"
                f"Explanation: {node['explanation'][:1800]}\n"
                f"Objectives: {node['objectives']}"
            )
    document_id = context.get("document_id")
    if document_id:
        document = conn.execute("SELECT title FROM documents WHERE id = ?", (int(document_id),)).fetchone()
        if document:
            page = context.get("page")
            selection = str(context.get("selection") or "")[:2500]
            parts.append(
                f"Immersive reading: the learner has '{document['title']}' open"
                + (f" on page {page}" if page else "") + ".\n"
                + (f"Selected passage:\n\"{selection}\"\nStay grounded in this passage; cite the document and page." if selection else "")
            )
    skill_id = context.get("skill_id")
    if skill_id:
        skill = conn.execute(
            "SELECT name, content, approved, enabled FROM skills WHERE id = ?", (int(skill_id),)
        ).fetchone()
        if skill and skill["approved"] and skill["enabled"]:
            parts.append(f"Active skill/persona: {skill['name']}\n{skill['content'][:3000]}")
    if context.get("ielts"):
        parts.append(
            "IELTS Academic context: give criterion-based feedback (Task Achievement/Response, Coherence & "
            "Cohesion, Lexical Resource, Grammatical Range & Accuracy). Bands are AI estimates, never official."
        )
    book_id = context.get("book_id")
    if book_id:
        book = conn.execute("SELECT title FROM books WHERE id = ?", (int(book_id),)).fetchone()
        chapter_id = context.get("chapter_id")
        chapter = conn.execute("SELECT title, summary FROM book_chapters WHERE id = ?", (int(chapter_id),)).fetchone() if chapter_id else None
        if book:
            parts.append(
                f"Interactive book: '{book['title']}'"
                + (f", chapter '{chapter['title']}': {chapter['summary'][:600]}" if chapter else "")
                + ". Answer in the context of this chapter; do not invent content it does not contain."
            )
    return "\n\n".join(parts)


def _build_system(conn: sqlite3.Connection, session: sqlite3.Row, mode: str, hint_level: int, query: str) -> str:
    project_id = session["project_id"]
    lesson_text = _lesson_context(conn, session["lesson_id"])
    context_text = _session_context(conn, json_loads(session["context"], {}))
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=query, limit=5)
    library_context = retrieval.context_for_prompt(conn, project_id=project_id, query=query, limit=3, max_chars=3000)
    return "\n\n".join(part for part in [
        TEACHING_SYSTEM,
        f"Teaching mode: {MODES[mode]['label']}. {MODES[mode]['instruction']}",
        f"Hint policy: {HINT_INSTRUCTIONS[hint_level]}",
        project.snapshot_for_prompt(conn, project_id),
        lesson_text,
        context_text,
        memory_context,
        library_context,
        "You may call tools to look things up, save a mistake, search documents or check a calculation. "
        "Use them only when they genuinely help, and never claim to have saved something unless a tool did it.",
    ] if part)


def _persist_assistant(
    conn: sqlite3.Connection,
    session: sqlite3.Row,
    content: str,
    hint_level: int,
    mode: str,
    tool_calls: list[dict[str, Any]],
    reasoning_mode: str | None,
    *,
    cancelled: bool = False,
    error: str | None = None,
) -> int:
    meta = {
        "hint_level": hint_level,
        "mode": mode,
        "tool_calls": tool_calls,
        "reasoning": reasoning_mode or "default",
        "cancelled": cancelled,
    }
    if error:
        meta["error"] = error[:500]
    cursor = conn.execute(
        "INSERT INTO messages(session_id, project_id, role, content, meta, created_at) VALUES(?,?,?,?,?,?)",
        (session["id"], session["project_id"], "assistant", content, json_dumps(meta), now_iso()),
    )
    if session["lesson_id"]:
        conn.execute(
            "UPDATE lessons SET status = CASE WHEN status = 'not_started' THEN 'in_progress' ELSE status END, "
            "updated_at = ? WHERE id = ?", (now_iso(), session["lesson_id"])
        )
    conn.commit()
    return int(cursor.lastrowid)


def send_message(
    conn: sqlite3.Connection,
    session_id: int,
    content: str,
    *,
    hint_level: int = 0,
    reasoning_mode: str | None = None,
) -> dict[str, Any]:
    content = (content or "").strip()
    if not content:
        raise ValueError("Message cannot be empty")
    if len(content) > 20_000:
        raise ValueError("Message is too long")
    hint_level = max(0, min(4, int(hint_level)))
    session = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not session:
        raise NotFoundError("Session not found")
    if session["ended_at"]:
        raise ValueError("This session has ended. Start a new one.")
    project_id = session["project_id"]
    mode = session["mode"] if session["mode"] in MODES else "socratic"
    user_cursor = conn.execute(
        "INSERT INTO messages(session_id, project_id, role, content, meta, created_at) VALUES(?,?,?,?,?,?)",
        (session_id, project_id, "user", content, json_dumps({"hint_level": hint_level}), now_iso()),
    )
    if session["title"] in {item["label"] for item in MODES.values()}:
        conn.execute("UPDATE sessions SET title = ? WHERE id = ?", (content[:70], session_id))
    conn.commit()

    system = _build_system(conn, session, mode, hint_level, content)

    from ..tools import default_registry

    registry = default_registry()
    if mode == "exam":
        from ..tools.registry import ToolRegistry

        registry = ToolRegistry()
    try:
        with activity.tutoring():
            result = llm.agent_loop(
                conn, project_id=project_id, system=system, history=_history(conn, session_id),
                registry=registry, reasoning=reasoning_mode,
            )
    except Exception:
        # Do not leave a user message that the UI thinks was never sent:
        # otherwise a retry duplicates it in the conversation history.
        conn.execute("DELETE FROM messages WHERE id = ?", (user_cursor.lastrowid,))
        conn.commit()
        raise
    answer = result["content"] or (
        "I could not produce an answer. Nothing was lost: your message is saved, so you can retry or rephrase it."
    )
    tool_calls = [{"name": call["name"], "arguments": call["arguments"]} for call in result["tool_calls"]]
    message_id = _persist_assistant(conn, session, answer, hint_level, mode, tool_calls, reasoning_mode)
    message_row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
    return {
        "message": {**dict(message_row), "meta": json_loads(message_row["meta"], {})},
        "tool_calls": tool_calls,
        "user_message_id": user_cursor.lastrowid,
        "hint_level": hint_level,
    }


def stream_message(
    conn: sqlite3.Connection,
    session_id: int,
    content: str,
    *,
    hint_level: int = 0,
    reasoning_mode: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream one teaching turn as events while persisting exactly once.

    On cancellation a partial answer is saved with meta.cancelled; if nothing
    was produced the user message is removed. That keeps reloads duplicate-free.
    """
    content = (content or "").strip()
    if not content:
        raise ValueError("Message cannot be empty")
    if len(content) > 20_000:
        raise ValueError("Message is too long")
    hint_level = max(0, min(4, int(hint_level)))
    session = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not session:
        raise NotFoundError("Session not found")
    if session["ended_at"]:
        raise ValueError("This session has ended. Start a new one.")
    mode = session["mode"] if session["mode"] in MODES else "socratic"
    user_cursor = conn.execute(
        "INSERT INTO messages(session_id, project_id, role, content, meta, created_at) VALUES(?,?,?,?,?,?)",
        (session_id, session["project_id"], "user", content, json_dumps({"hint_level": hint_level}), now_iso()),
    )
    if session["title"] in {item["label"] for item in MODES.values()}:
        conn.execute("UPDATE sessions SET title = ? WHERE id = ?", (content[:70], session_id))
    conn.commit()

    parts: list[str] = []
    tools_used: list[dict[str, Any]] = []
    persisted = False
    try:
        yield {"type": "meta", "session_id": session_id, "user_message_id": user_cursor.lastrowid}
        system = _build_system(conn, session, mode, hint_level, content)

        from ..tools import default_registry

        registry = default_registry()
        if mode == "exam":
            from ..tools.registry import ToolRegistry

            registry = ToolRegistry()
        with activity.tutoring():
            for event in llm.agent_stream(
                conn, project_id=session["project_id"], system=system,
                history=_history(conn, session_id), registry=registry, reasoning=reasoning_mode,
            ):
                if event["type"] == "token":
                    parts.append(event["text"])
                    yield event
                elif event["type"] in {"tool_start", "tool_result"}:
                    yield event
                elif event["type"] == "done":
                    tools_used = [{"name": call["name"], "arguments": call["arguments"]} for call in event["tool_calls"]]
                    final = event["content"] or "".join(parts)
                    message_id = _persist_assistant(
                        conn, session, final, hint_level, mode, tools_used, reasoning_mode
                    )
                    persisted = True
                    yield {"type": "done", "message_id": message_id, "hint_level": hint_level, "tool_calls": tools_used}
                    return
    except (GeneratorExit, asyncio.CancelledError):
        if not persisted:
            partial = "".join(parts).strip()
            if partial:
                _persist_assistant(
                    conn, session, partial, hint_level, mode, tools_used, reasoning_mode, cancelled=True
                )
            else:
                conn.execute("DELETE FROM messages WHERE id = ?", (user_cursor.lastrowid,))
                conn.commit()
        raise
    except Exception as exc:  # noqa: BLE001 - delivered as an SSE error event
        if not persisted:
            partial = "".join(parts).strip()
            if partial:
                _persist_assistant(
                    conn, session, partial, hint_level, mode, tools_used, reasoning_mode,
                    cancelled=True, error=str(exc),
                )
            else:
                conn.execute("DELETE FROM messages WHERE id = ?", (user_cursor.lastrowid,))
                conn.commit()
        yield {"type": "error", "message": str(exc)}


def end_session(conn: sqlite3.Connection, session_id: int) -> dict[str, Any]:
    session = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not session:
        raise NotFoundError("Session not found")
    if session["ended_at"]:
        return get_session(conn, session_id)
    messages = conn.execute(
        "SELECT role, content FROM messages WHERE session_id = ? AND role IN ('user','assistant') ORDER BY id",
        (session_id,),
    ).fetchall()
    summary = ""
    key_learnings: list[str] = []
    unresolved: list[str] = []
    next_step = ""
    summary_generated = False
    if messages:
        transcript = "\n".join(f"{row['role'].upper()}: {row['content'][:1200]}" for row in messages[-16:])
        try:
            data = llm.chat_json(
                conn,
                f"Transcript:\n{transcript}\n\nSummarise this learning session for the learner's memory. "
                "Be concrete and honest. Return JSON with keys summary (2-4 sentences), "
                "key_learnings (array), unresolved (array), next_step (string).",
                system="You summarise learning sessions. Only state what the transcript supports.",
                schema={
                    "type": "object",
                    "properties": {
                        "summary": {"type": "string"},
                        "key_learnings": {"type": "array", "items": {"type": "string"}},
                        "unresolved": {"type": "array", "items": {"type": "string"}},
                        "next_step": {"type": "string"},
                    },
                    "required": ["summary", "key_learnings", "unresolved", "next_step"],
                },
                temperature=0.3,
                num_predict=600,
            )
            summary = str(data.get("summary") or "")[:2000]
            key_learnings = [str(item)[:300] for item in (data.get("key_learnings") or [])][:6]
            unresolved = [str(item)[:300] for item in (data.get("unresolved") or [])][:6]
            next_step = str(data.get("next_step") or "")[:500]
            summary_generated = bool(summary)
        except (llm.LLMError, llm.OllamaError):
            summary = f"Session with {len(messages)} messages ended. Automatic summary was unavailable (local model offline)."
    conn.execute(
        "UPDATE sessions SET ended_at = ?, summary = ? WHERE id = ?", (now_iso(), summary, session_id)
    )
    conn.commit()
    if summary and summary_generated:
        memory.add_memory(
            conn,
            project_id=session["project_id"],
            layer="episodic",
            content=(
                f"Session ({session['mode']}): {summary} Key learnings: {'; '.join(key_learnings)}. "
                f"Unresolved: {'; '.join(unresolved)}. Next: {next_step}"
            ),
            importance=0.6,
            source="session",
            meta={"session_id": session_id},
        )
    return get_session(conn, session_id)


def delete_session(conn: sqlite3.Connection, session_id: int) -> bool:
    cursor = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    conn.commit()
    return cursor.rowcount > 0


def modes() -> list[dict[str, Any]]:
    return [{"id": key, **value} for key, value in MODES.items()]
