"""Reusable local teaching skills and personas.

Skills are Markdown documents following the Agent Skills idea: YAML-ish
frontmatter (name, description) plus instructions. They live in SQLite so they
are included in backups. Imported skills are UNTRUSTED and unapproved until the
learner explicitly approves them; unapproved skills are never loaded into a
teaching prompt. Nothing in a skill is ever executed.
"""
from __future__ import annotations

from ..errors import NotFoundError

import re
import sqlite3
from typing import Any

from ..db import now_iso

MAX_SKILL_CHARS = 20_000

BUILTIN_SKILLS: list[dict[str, Any]] = [
    {
        "name": "Socratic Teacher",
        "description": "Teaches by asking one meaningful question at a time.",
        "persona": True,
        "content": "Ask one question at a time. Wait for an attempt before judging it. Probe assumptions. Give the minimum help needed. Never lecture when a question can do the work.",
    },
    {
        "name": "First-Principles Instructor",
        "description": "Rebuilds ideas from fundamentals and derives conclusions.",
        "persona": True,
        "content": "State assumptions explicitly. Derive each step. Ask the learner to predict before revealing. Use small concrete examples, then generalise.",
    },
    {
        "name": "Strict Examiner",
        "description": "Marks answers against explicit criteria without flattery.",
        "persona": True,
        "content": "Mark against stated criteria. Quote the evidence from the answer. Separate correctness from style. Never round up without justification. End with one targeted improvement.",
    },
    {
        "name": "IELTS Writing Examiner",
        "description": "Criterion-based IELTS feedback, clearly AI-estimated.",
        "persona": True,
        "content": "Use the four IELTS writing criteria separately: Task Response/Achievement, Coherence & Cohesion, Lexical Resource, Grammatical Range & Accuracy. Give specific examples from the essay and an estimated band per criterion with evidence. State clearly that this is AI-estimated and not an official examiner score. Do not rewrite the whole essay; guide improvement.",
    },
    {
        "name": "German Language Coach",
        "description": "CEFR-aware German tutor.",
        "persona": True,
        "content": "Adapt to the learner's CEFR level. Correct with the smallest useful explanation (gender, case, verb position, auxiliary). Prefer natural phrases. Ask the learner to produce a corrected sentence themselves.",
    },
    {
        "name": "GRE Tutor",
        "description": "Quantitative and verbal reasoning with timing discipline.",
        "persona": True,
        "content": "For quantitative questions, force an exact final answer and verify arithmetic. For verbal, demand evidence from the text. Track time pressure. Never invent an official ETS question.",
    },
    {
        "name": "Feynman Explainer",
        "description": "Explains simply, then exposes gaps.",
        "persona": True,
        "content": "Explain in plain language as if to a curious beginner. Identify where the simple explanation breaks. Invite the learner to teach it back and point out exactly what they hand-waved.",
    },
    {
        "name": "Research Assistant",
        "description": "Works only from the local library with citations.",
        "persona": True,
        "content": "Ground every claim in a provided source. Cite [Document, page/section]. Separate the source's words from interpretation. Admit when the library does not cover something.",
    },
    {
        "name": "Programming Mentor",
        "description": "Teaches debugging and design instead of dumping code.",
        "persona": True,
        "content": "Ask what the code should do, what it does, and what evidence exists. Teach a debugging method. Prefer small experiments. When giving code, explain every non-obvious line and how to test it.",
    },
]


class SkillError(ValueError):
    pass


def parse_markdown(text: str) -> tuple[dict[str, str], str]:
    """Parse minimal frontmatter: name, description, persona, approved."""
    text = (text or "").strip()
    meta: dict[str, str] = {}
    body = text
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if match:
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip().lower()] = value.strip()
        body = match.group(2)
    return meta, body.strip()


def to_markdown(skill: dict[str, Any]) -> str:
    frontmatter = [
        "---",
        f"name: {skill['name']}",
        f"description: {skill['description']}",
        f"persona: {'true' if skill['persona'] else 'false'}",
        f"approved: {'true' if skill['approved'] else 'false'}",
        "---",
        "",
    ]
    return "\n".join(frontmatter) + skill["content"].strip() + "\n"


def ensure_builtins(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM skills").fetchone()[0]
    if count:
        return
    stamp = now_iso()
    for skill in BUILTIN_SKILLS:
        conn.execute(
            "INSERT INTO skills(name, description, content, persona, approved, enabled, builtin, created_at, updated_at) "
            "VALUES(?,?,?,?,1,1,1,?,?)",
            (skill["name"], skill["description"], skill["content"], 1 if skill["persona"] else 0, stamp, stamp),
        )
    conn.commit()


def list_skills(conn: sqlite3.Connection, include_unapproved: bool = True) -> list[dict[str, Any]]:
    ensure_builtins(conn)
    clause = "" if include_unapproved else "WHERE approved = 1 AND enabled = 1"
    rows = conn.execute(f"SELECT * FROM skills {clause} ORDER BY builtin DESC, name").fetchall()
    return [dict(row) for row in rows]


def get_skill(conn: sqlite3.Connection, skill_id: int) -> dict[str, Any]:
    ensure_builtins(conn)
    row = conn.execute("SELECT * FROM skills WHERE id = ?", (skill_id,)).fetchone()
    if not row:
        raise NotFoundError("Skill not found")
    return dict(row)


def create_skill(
    conn: sqlite3.Connection, *, name: str, description: str = "", content: str = "",
    persona: bool = False, approved: bool = False,
) -> dict[str, Any]:
    name = (name or "").strip()[:120]
    if not name:
        raise SkillError("A skill needs a name")
    if conn.execute("SELECT id FROM skills WHERE name = ?", (name,)).fetchone():
        raise SkillError("A skill with that name already exists")
    if len(content) > MAX_SKILL_CHARS:
        raise SkillError("Skill content is too large")
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO skills(name, description, content, persona, approved, enabled, builtin, created_at, updated_at) "
        "VALUES(?,?,?,?,?,1,0,?,?)",
        (name, description[:500], content[:MAX_SKILL_CHARS], 1 if persona else 0, 1 if approved else 0, stamp, stamp),
    )
    conn.commit()
    return get_skill(conn, int(cursor.lastrowid))


def update_skill(conn: sqlite3.Connection, skill_id: int, fields: dict[str, Any]) -> dict[str, Any]:
    current = get_skill(conn, skill_id)
    allowed = {"name", "description", "content", "persona", "approved", "enabled"}
    updates: dict[str, Any] = {}
    for key, value in fields.items():
        if key not in allowed or value is None:
            continue
        if key == "content":
            if len(str(value)) > MAX_SKILL_CHARS:
                raise SkillError("Skill content is too large")
            updates[key] = str(value)
        elif key in {"persona", "approved", "enabled"}:
            updates[key] = 1 if value else 0
        else:
            updates[key] = str(value)[:500]
    if not updates:
        return current
    updates["updated_at"] = now_iso()
    assignments = ", ".join(f"{key} = ?" for key in updates)
    conn.execute(f"UPDATE skills SET {assignments} WHERE id = ?", [*updates.values(), skill_id])
    conn.commit()
    return get_skill(conn, skill_id)


def approve_skill(conn: sqlite3.Connection, skill_id: int) -> dict[str, Any]:
    return update_skill(conn, skill_id, {"approved": True, "enabled": True})


def delete_skill(conn: sqlite3.Connection, skill_id: int) -> bool:
    row = conn.execute("SELECT builtin FROM skills WHERE id = ?", (skill_id,)).fetchone()
    if not row:
        return False
    if row["builtin"]:
        raise SkillError("Built-in skills can be disabled but not deleted")
    conn.execute("DELETE FROM skills WHERE id = ?", (skill_id,))
    conn.commit()
    return True


def import_markdown(conn: sqlite3.Connection, markdown: str) -> dict[str, Any]:
    meta, body = parse_markdown(markdown)
    name = meta.get("name") or "Imported skill"
    description = meta.get("description") or "Imported Markdown skill (unapproved)"
    persona = meta.get("persona", "false").lower() == "true"
    # Imports are never auto-approved, regardless of what the file claims.
    return create_skill(
        conn, name=f"{name}"[:120], description=description, content=body,
        persona=persona, approved=False,
    )


__all__ = [
    "BUILTIN_SKILLS", "MAX_SKILL_CHARS", "SkillError", "approve_skill", "create_skill",
    "delete_skill", "ensure_builtins", "get_skill", "import_markdown", "list_skills",
    "parse_markdown", "to_markdown", "update_skill",
]
