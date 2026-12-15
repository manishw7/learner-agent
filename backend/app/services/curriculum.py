"""AI-assisted, diagnostic-driven curriculum generation.

Qwen proposes the roadmap; Python validates, persists and owns all updates.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import llm, memory, project, retrieval

MODULE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "summary": {"type": "string"},
        "rationale": {"type": "string"},
        "modules": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "objectives": {"type": "array", "items": {"type": "string"}},
                    "prerequisites": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "description", "objectives", "prerequisites"],
            },
        },
    },
    "required": ["title", "summary", "rationale", "modules"],
}

LESSON_PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "modules": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "lessons": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "summary": {"type": "string"},
                                "kind": {"type": "string", "enum": ["lesson", "practice", "assessment"]},
                                "objectives": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["title", "summary", "kind", "objectives"],
                        },
                    },
                },
                "required": ["title", "lessons"],
            },
        }
    },
    "required": ["modules"],
}

CURRICULUM_SYSTEM = (
    "You are an expert curriculum designer for a single learner. Build a realistic, sequenced roadmap "
    "from the learner's actual starting point to their objective. Modules must have clear prerequisites, "
    "and lessons must be small enough to finish in one sitting. Prefer fewer, well-targeted modules over "
    "a generic syllabus. If diagnostic evidence exists, address weak areas first and skip mastered ones. "
    "Do not invent the learner's knowledge: use only the supplied context. Return only the requested JSON."
)

LESSON_SYSTEM = (
    "You are a precise, patient teacher writing a self-contained lesson for one learner. "
    "Use their objective and current level. Ground factual claims in the supplied library excerpts when "
    "they exist, and cite them as [Document, p.N] or [Document, section]. Never invent citations. "
    "If the library does not cover something, teach from general knowledge without pretending to cite. "
    "Return only the requested JSON."
)


def _diagnostic_context(conn: sqlite3.Connection, run_id: int | None) -> str:
    if not run_id:
        return ""
    run = conn.execute("SELECT * FROM diagnostic_runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        return ""
    items = conn.execute(
        "SELECT question, answer, outcome, misconception, confidence FROM diagnostic_items "
        "WHERE run_id = ? ORDER BY order_index",
        (run_id,),
    ).fetchall()
    lines = [f"Diagnostic summary: {run['summary'] or 'not summarized'}"]
    if run["weaknesses"]:
        lines.append(f"Identified weaknesses: {run['weaknesses']}")
    for item in items:
        lines.append(
            f"- Q: {item['question'][:220]} | outcome: {item['outcome']} | confidence: {item['confidence']} "
            f"| misconception: {item['misconception'] or 'none recorded'}"
        )
    return "\n".join(lines)


def _scaffold_lessons(module_title: str, objectives: list[Any]) -> list[dict[str, Any]]:
    focus = "; ".join(str(item) for item in objectives[:3]) or module_title
    return [
        {
            "title": f"{module_title}: core ideas",
            "summary": f"Work through the fundamentals. Focus: {focus}.",
            "kind": "lesson",
            "objectives": [str(item) for item in objectives[:4]],
        },
        {
            "title": f"{module_title}: applied practice",
            "summary": "Solve problems that force you to use the module's concepts, not just recognise them.",
            "kind": "practice",
            "objectives": [str(item) for item in objectives[:3]],
        },
        {
            "title": f"{module_title}: mastery check",
            "summary": "Closed-book check to verify you can apply this module independently.",
            "kind": "assessment",
            "objectives": [str(item) for item in objectives[:4]],
        },
    ]


def get_curriculum(conn: sqlite3.Connection, project_id: int, include_inactive: bool = False) -> dict[str, Any] | None:
    clause = "" if include_inactive else "AND active = 1"
    curriculum = conn.execute(
        f"SELECT * FROM curricula WHERE project_id = ? {clause} ORDER BY active DESC, version DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    if not curriculum:
        return None
    modules = conn.execute(
        "SELECT * FROM modules WHERE curriculum_id = ? ORDER BY order_index", (curriculum["id"],)
    ).fetchall()
    result = dict(curriculum)
    result["modules"] = []
    for module in modules:
        lessons = conn.execute(
            "SELECT id, title, summary, kind, status, order_index, objectives, completed_at FROM lessons "
            "WHERE module_id = ? ORDER BY order_index",
            (module["id"],),
        ).fetchall()
        item = dict(module)
        item["objectives"] = json_loads(item["objectives"], [])
        item["prerequisites"] = json_loads(item["prerequisites"], [])
        item["lessons"] = [{**dict(lesson), "objectives": json_loads(lesson["objectives"], [])} for lesson in lessons]
        result["modules"].append(item)
    return result


def generate_curriculum(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    diagnostic_run_id: int | None = None,
    extra_instructions: str = "",
) -> dict[str, Any]:
    proj = project.get_project(conn, project_id)
    memory_context = memory.context_for_prompt(
        conn, project_id=project_id, query=f"curriculum for {proj['objective'] or proj['name']}", limit=6
    )
    library_context = retrieval.context_for_prompt(
        conn, project_id=project_id, query=proj["objective"] or proj["name"], limit=3, max_chars=2500
    )
    prompt = "\n\n".join(
        part for part in [
            project.snapshot_for_prompt(conn, project_id),
            _diagnostic_context(conn, diagnostic_run_id),
            memory_context,
            library_context,
            f"Extra instructions from the learner: {extra_instructions}" if extra_instructions else "",
            "Design exactly 4 or 5 modules for this learner. Be concise: each description is at most two "
            "sentences, each module has 3 to 5 short objectives and at most 3 prerequisites. Write in English "
            "unless the objective is clearly for another language. Return JSON matching the schema.",
        ] if part
    )
    try:
        data = llm.chat_json(
            conn, prompt, system=CURRICULUM_SYSTEM, schema=MODULE_SCHEMA, temperature=0.4, num_predict=3500
        )
    except llm.LLMError:
        # The 9B model can be verbose; retry with a much tighter brief rather than failing the learner.
        data = llm.chat_json(
            conn,
            prompt + "\n\nIMPORTANT: the previous attempt was too long. Return exactly 3 modules. "
            "One-sentence descriptions, exactly 3 very short objectives per module, and empty prerequisites "
            "unless strictly necessary. No extra prose.",
            system=CURRICULUM_SYSTEM,
            schema=MODULE_SCHEMA,
            temperature=0.2,
            num_predict=2200,
        )

    modules = data.get("modules") or []
    if not modules:
        raise llm.LLMError("The model returned a curriculum without modules")
    modules = modules[:8]

    # Second, smaller call: lessons per module. If it fails, scaffold honestly.
    lessons_by_module: dict[str, list[dict[str, Any]]] = {}
    lessons_by_index: dict[int, list[dict[str, Any]]] = {}
    lesson_note = ""
    try:
        outline = "\n".join(
            f"- {str(m.get('title') or '')}: {str(m.get('description') or '')[:200]} "
            f"(objectives: {'; '.join(str(o) for o in (m.get('objectives') or [])[:4])})"
            for m in modules
        )
        lesson_data = llm.chat_json(
            conn,
            f"Modules:\n{outline}\n\nFor EACH module above write 2 to 4 small lessons (a mix of lesson, practice and a "
            "final assessment). Use each module title EXACTLY as given. Keep summaries to one sentence. "
            "Return JSON matching the schema.",
            system=CURRICULUM_SYSTEM,
            schema=LESSON_PLAN_SCHEMA,
            temperature=0.5,
            num_predict=2400,
        )
        for entry_index, entry in enumerate(lesson_data.get("modules") or []):
            key = str(entry.get("title") or "").strip().lower()
            if entry.get("lessons"):
                lessons_by_module[key] = entry["lessons"]
                lessons_by_index[entry_index] = entry["lessons"]
    except (llm.LLMError, llm.OllamaError):
        lesson_note = "Some lesson outlines were scaffolded deterministically because the local model did not finish the detailed plan."

    stamp = now_iso()
    conn.execute("UPDATE curricula SET active = 0 WHERE project_id = ?", (project_id,))
    version = conn.execute(
        "SELECT COALESCE(MAX(version), 0) + 1 FROM curricula WHERE project_id = ?", (project_id,)
    ).fetchone()[0]
    cursor = conn.execute(
        "INSERT INTO curricula(project_id, title, summary, rationale, source, version, active, created_at) "
        "VALUES(?,?,?,?,?,?,1,?)",
        (
            project_id,
            str(data.get("title") or f"{proj['name']} roadmap")[:200],
            str(data.get("summary") or "")[:2000],
            str(data.get("rationale") or "")[:3000] + (f"\n\n{lesson_note}" if lesson_note else ""),
            "diagnostic" if diagnostic_run_id else "objective",
            int(version),
            stamp,
        ),
    )
    curriculum_id = int(cursor.lastrowid)
    lesson_count = 0
    for module_index, module in enumerate(modules):
        title = str(module.get("title") or f"Module {module_index + 1}")[:200]
        module_cursor = conn.execute(
            "INSERT INTO modules(curriculum_id, project_id, title, description, objectives, prerequisites, "
            "order_index, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (
                curriculum_id, project_id, title,
                str(module.get("description") or "")[:2000],
                json_dumps([str(o)[:300] for o in (module.get("objectives") or [])][:10]),
                json_dumps([str(p)[:200] for p in (module.get("prerequisites") or [])][:10]),
                module_index, stamp, stamp,
            ),
        )
        module_id = int(module_cursor.lastrowid)
        planned = (
            lessons_by_module.get(title.strip().lower())
            or lessons_by_index.get(module_index)
            or _scaffold_lessons(title, module.get("objectives") or [])
        )
        for lesson_index, lesson in enumerate(planned[:8]):
            kind = lesson.get("kind") if lesson.get("kind") in {"lesson", "practice", "assessment"} else "lesson"
            conn.execute(
                "INSERT INTO lessons(module_id, project_id, title, summary, objectives, kind, order_index, "
                "created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    module_id, project_id,
                    str(lesson.get("title") or f"Lesson {lesson_index + 1}")[:200],
                    str(lesson.get("summary") or "")[:1000],
                    json_dumps([str(o)[:300] for o in (lesson.get("objectives") or [])][:8]),
                    kind, lesson_index, stamp, stamp,
                ),
            )
            lesson_count += 1
    conn.commit()
    memory.add_memory(
        conn,
        project_id=project_id,
        layer="project",
        content=(
            f"Curriculum v{version} created with {len(modules)} modules and {lesson_count} lessons. "
            f"Focus: {data.get('summary', '')[:400]}"
        ),
        importance=0.75,
        source="curriculum",
    )
    return get_curriculum(conn, project_id) or {}


def generate_lesson(conn: sqlite3.Connection, lesson_id: int) -> dict[str, Any]:
    lesson = conn.execute(
        "SELECT l.*, m.title AS module_title, m.objectives AS module_objectives, m.id AS module_id "
        "FROM lessons l JOIN modules m ON m.id = l.module_id WHERE l.id = ?",
        (lesson_id,),
    ).fetchone()
    if not lesson:
        raise ValueError("Lesson not found")
    project_id = lesson["project_id"]
    proj = project.get_project(conn, project_id)
    objectives = json_loads(lesson["objectives"], []) or json_loads(lesson["module_objectives"], [])
    query = f"{lesson['title']} {lesson['module_title']} {proj['objective']}"
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=query, limit=5)
    library_context = retrieval.context_for_prompt(
        conn, project_id=project_id, query=query, limit=4, max_chars=3000
    )
    prompt = "\n\n".join(part for part in [
        project.snapshot_for_prompt(conn, project_id),
        f"Module: {lesson['module_title']}",
        f"Lesson: {lesson['title']}",
        f"Lesson summary: {lesson['summary']}",
        f"Objectives: {objectives}",
        memory_context,
        library_context,
        "Write the lesson as Markdown (300-500 words) with these sections: Why this matters, Core idea, "
        "Worked example, Common mistake, Check yourself (2 questions with answers hidden under an 'Answer' line), "
        "and One practice task. Keep it tight. Adapt to the learner's recorded weaknesses. Return JSON with keys "
        "'content' (the full Markdown), 'key_takeaways' (array of 2-3 short strings) and 'flashcard_suggestions' "
        "(array of 0-2 objects with 'front' and 'back').",
    ] if part)
    lesson_schema = {
        "type": "object",
        "properties": {
            "content": {"type": "string"},
            "key_takeaways": {"type": "array", "items": {"type": "string"}},
            "flashcard_suggestions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"front": {"type": "string"}, "back": {"type": "string"}},
                    "required": ["front", "back"],
                },
            },
        },
        "required": ["content"],
    }
    try:
        data = llm.chat_json(
            conn, prompt, system=LESSON_SYSTEM, schema=lesson_schema, temperature=0.5, num_predict=3500
        )
    except llm.LLMError:
        data = llm.chat_json(
            conn,
            prompt + "\n\nIMPORTANT: the previous attempt was too long. Keep the entire lesson under 250 words, "
            "with at most 2 check questions and NO flashcard suggestions. Return compact JSON.",
            system=LESSON_SYSTEM,
            schema=lesson_schema,
            temperature=0.2,
            num_predict=1800,
        )
    content = str(data.get("content") or "").strip()
    if not content:
        raise llm.LLMError("The model returned an empty lesson")
    takeaways = [str(item)[:300] for item in (data.get("key_takeaways") or [])][:5]
    if takeaways:
        content += "\n\n### Key takeaways\n" + "\n".join(f"- {item}" for item in takeaways)
    conn.execute(
        "UPDATE lessons SET content = ?, status = CASE WHEN status = 'not_started' THEN 'in_progress' ELSE status END, "
        "updated_at = ? WHERE id = ?",
        (content, now_iso(), lesson_id),
    )
    conn.commit()
    memory.add_memory(
        conn,
        project_id=project_id,
        layer="semantic",
        content=f"Lesson '{lesson['title']}' studied. Key ideas: {'; '.join(takeaways)[:500]}",
        importance=0.6,
        source="lesson",
        meta={"lesson_id": lesson_id},
    )
    return {
        "lesson_id": lesson_id,
        "content": content,
        "flashcard_suggestions": [
            {"front": str(card.get("front") or "")[:500], "back": str(card.get("back") or "")[:1000]}
            for card in (data.get("flashcard_suggestions") or [])[:3]
            if card.get("front") and card.get("back")
        ],
    }


def update_module(conn: sqlite3.Connection, module_id: int, fields: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM modules WHERE id = ?", (module_id,)).fetchone()
    if not row:
        raise ValueError("Module not found")
    allowed = {"title", "description", "status", "order_index", "mastery", "mastery_source"}
    updates = {key: value for key, value in fields.items() if key in allowed and value is not None}
    if "status" in updates and updates["status"] not in {"not_started", "in_progress", "completed"}:
        raise ValueError("Invalid module status")
    if "mastery" in updates:
        updates["mastery"] = max(0.0, min(1.0, float(updates["mastery"])))
    if not updates:
        return dict(row)
    updates["updated_at"] = now_iso()
    assignments = ", ".join(f"{key} = ?" for key in updates)
    conn.execute(f"UPDATE modules SET {assignments} WHERE id = ?", [*updates.values(), module_id])
    conn.commit()
    return dict(conn.execute("SELECT * FROM modules WHERE id = ?", (module_id,)).fetchone())


def update_lesson(conn: sqlite3.Connection, lesson_id: int, fields: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    if not row:
        raise ValueError("Lesson not found")
    allowed = {"title", "summary", "content", "status", "order_index"}
    updates = {key: value for key, value in fields.items() if key in allowed and value is not None}
    if "status" in updates:
        if updates["status"] not in {"not_started", "in_progress", "completed"}:
            raise ValueError("Invalid lesson status")
        if updates["status"] == "completed":
            updates["completed_at"] = now_iso()
    if not updates:
        return dict(row)
    updates["updated_at"] = now_iso()
    assignments = ", ".join(f"{key} = ?" for key in updates)
    conn.execute(f"UPDATE lessons SET {assignments} WHERE id = ?", [*updates.values(), lesson_id])
    conn.commit()
    return dict(conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone())


def create_lesson_manual(
    conn: sqlite3.Connection, module_id: int, title: str, summary: str = "", kind: str = "lesson"
) -> dict[str, Any]:
    module = conn.execute("SELECT * FROM modules WHERE id = ?", (module_id,)).fetchone()
    if not module:
        raise ValueError("Module not found")
    order = conn.execute(
        "SELECT COALESCE(MAX(order_index), -1) + 1 FROM lessons WHERE module_id = ?", (module_id,)
    ).fetchone()[0]
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO lessons(module_id, project_id, title, summary, kind, order_index, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (module_id, module["project_id"], title.strip() or "Untitled lesson", summary, kind, order, stamp, stamp),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM lessons WHERE id = ?", (cursor.lastrowid,)).fetchone())
