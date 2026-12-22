"""Project lifecycle, progress summaries and the contextual side panel."""
from __future__ import annotations

from ..errors import NotFoundError

import sqlite3
from datetime import date, datetime, timezone
from typing import Any

from ..db import json_loads, now_iso
from . import memory

CEFR_HOURS = {"a0": 0, "a1": 100, "a2": 200, "b1": 350, "b2": 600, "c1": 800, "c2": 1000}


class ProjectError(ValueError):
    pass


class NotFound(ProjectError, NotFoundError):
    pass


def _serialize(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def get_project(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not row:
        raise NotFound("Project not found")
    return _serialize(row)


def list_projects(conn: sqlite3.Connection, status: str = "active", include_archived: bool = False) -> list[dict[str, Any]]:
    if include_archived:
        rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM projects WHERE status = ? ORDER BY updated_at DESC", (status,)
        ).fetchall()
    return [_serialize(row) for row in rows]


def create_project(
    conn: sqlite3.Connection,
    *,
    name: str,
    description: str = "",
    objective: str = "",
    start_level: str = "",
    target_level: str = "",
    deadline: str | None = None,
    weekly_minutes: int = 300,
) -> dict[str, Any]:
    name = (name or "").strip()
    if not name:
        raise ProjectError("Project name is required")
    if weekly_minutes < 0 or weekly_minutes > 10080:
        raise ProjectError("Weekly minutes must be between 0 and 10080")
    if deadline:
        try:
            date.fromisoformat(deadline)
        except ValueError as exc:
            raise ProjectError("Deadline must be an ISO date (YYYY-MM-DD)") from exc
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO projects(name, description, objective, start_level, target_level, deadline, "
        "weekly_minutes, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (name, description.strip(), objective.strip(), start_level.strip(), target_level.strip(),
         deadline, weekly_minutes, stamp, stamp),
    )
    project_id = int(cursor.lastrowid)
    target = str(objective or description or 'not specified yet').strip().rstrip('.'),
    memory.add_memory(
        conn,
        project_id=project_id,
        layer="project",
        content=f"Project '{name}' created. Objective: {target}.",
        importance=0.8,
        source="project",
    )
    conn.commit()
    return get_project(conn, project_id)


def update_project(conn: sqlite3.Connection, project_id: int, fields: dict[str, Any]) -> dict[str, Any]:
    project = get_project(conn, project_id)
    allowed = {"name", "description", "objective", "start_level", "target_level", "deadline", "weekly_minutes", "status"}
    updates = {key: value for key, value in fields.items() if key in allowed and value is not None}
    if not updates:
        return project
    if "status" in updates and updates["status"] not in {"active", "archived", "completed"}:
        raise ProjectError("Invalid status")
    if "weekly_minutes" in updates:
        updates["weekly_minutes"] = int(updates["weekly_minutes"])
        if not 0 <= updates["weekly_minutes"] <= 10080:
            raise ProjectError("Weekly minutes must be between 0 and 10080")
    if "deadline" in updates and updates["deadline"]:
        date.fromisoformat(updates["deadline"])
    updates["updated_at"] = now_iso()
    assignments = ", ".join(f"{key} = ?" for key in updates)
    conn.execute(f"UPDATE projects SET {assignments} WHERE id = ?", [*updates.values(), project_id])
    conn.commit()
    return get_project(conn, project_id)


def feasibility(
    *,
    start_level: str,
    target_level: str,
    deadline: str | None,
    weekly_minutes: int,
) -> dict[str, Any]:
    """Honest, heuristic feasibility check. Never claims precision it doesn't have."""
    warnings: list[str] = []
    available_hours: float | None = None
    estimated_hours: float | None = None
    if deadline:
        days = (date.fromisoformat(deadline) - date.today()).days
        weeks = max(days, 0) / 7
        available_hours = round(weekly_minutes * weeks / 60, 1)
        if days <= 0:
            warnings.append("The deadline is in the past. Pick a future date.")
        start = (start_level or "").strip().lower()
        target = (target_level or "").strip().lower()
        if start in CEFR_HOURS and target in CEFR_HOURS and CEFR_HOURS[target] > CEFR_HOURS[start]:
            estimated_hours = CEFR_HOURS[target] - CEFR_HOURS[start]
            warnings.append(
                f"Language-level reference: reaching {target.upper()} from {start.upper()} usually takes "
                f"roughly {estimated_hours} guided hours. Your schedule provides about {available_hours} hours."
            )
            if available_hours < estimated_hours * 0.8:
                warnings.append(
                    "This timeline looks tight. Consider extending the deadline, increasing weekly time, "
                    "or narrowing the target. You can change the plan at any time."
                )
        if available_hours is not None and available_hours < 10:
            warnings.append("Less than 10 hours are available before the deadline, which is very little for a learning project.")
    else:
        warnings.append("No deadline set, so pace cannot be checked yet.")
    return {"available_hours": available_hours, "estimated_hours": estimated_hours, "warnings": warnings}


def project_stats(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    get_project(conn, project_id)
    lessons = conn.execute(
        "SELECT COUNT(*) AS total, SUM(l.status = 'completed') AS done FROM lessons l "
        "JOIN modules m ON m.id = l.module_id JOIN curricula c ON c.id = m.curriculum_id AND c.active = 1 "
        "WHERE l.project_id = ?",
        (project_id,),
    ).fetchone()
    modules = conn.execute(
        "SELECT COUNT(*) AS total, SUM(m.status = 'completed') AS done, AVG(m.mastery) AS mastery "
        "FROM modules m JOIN curricula c ON c.id = m.curriculum_id AND c.active = 1 "
        "WHERE m.project_id = ?",
        (project_id,),
    ).fetchone()
    cards = conn.execute(
        "SELECT COUNT(*) AS total, SUM(datetime(due) <= datetime(?)) AS due, SUM(state = 'review' AND stability >= 21) AS mature "
        "FROM flashcards WHERE project_id = ?",
        (now_iso(), project_id),
    ).fetchone()
    mistakes = conn.execute(
        "SELECT COUNT(*) AS total, SUM(resolved = 0) AS open FROM mistakes WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    attempts = conn.execute(
        "SELECT COUNT(*) AS total, AVG(score) AS avg_score FROM attempts WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    xp = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) AS xp FROM xp_events WHERE project_id = ?", (project_id,)
    ).fetchone()["xp"]
    last_session = conn.execute(
        "SELECT started_at FROM sessions WHERE project_id = ? ORDER BY id DESC LIMIT 1", (project_id,)
    ).fetchone()
    total_lessons = lessons["total"] or 0
    done_lessons = lessons["done"] or 0
    progress = round(100 * done_lessons / total_lessons, 1) if total_lessons else 0.0
    return {
        "lessons_total": total_lessons,
        "lessons_completed": done_lessons,
        "modules_total": modules["total"] or 0,
        "modules_completed": modules["done"] or 0,
        "mastery": round(float(modules["mastery"] or 0), 3),
        "cards_total": cards["total"] or 0,
        "cards_due": cards["due"] or 0,
        "cards_mature": cards["mature"] or 0,
        "mistakes_total": mistakes["total"] or 0,
        "mistakes_open": mistakes["open"] or 0,
        "attempts": attempts["total"] or 0,
        "accuracy": round(float(attempts["avg_score"] or 0), 3),
        "xp": int(xp),
        "progress_pct": progress,
        "last_session_at": last_session["started_at"] if last_session else None,
    }


def context_panel(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    project = get_project(conn, project_id)
    stats = project_stats(conn, project_id)
    active_module = conn.execute(
        "SELECT m.id, m.title, m.status, m.mastery FROM modules m "
        "JOIN curricula c ON c.id = m.curriculum_id AND c.active = 1 WHERE m.project_id = ? "
        "ORDER BY CASE m.status WHEN 'in_progress' THEN 0 WHEN 'not_started' THEN 1 ELSE 2 END, m.order_index LIMIT 1",
        (project_id,),
    ).fetchone()
    upcoming = conn.execute(
        "SELECT COUNT(*) AS count, MIN(due) AS next_due FROM flashcards WHERE project_id = ? AND datetime(due) > datetime(?)",
        (project_id, now_iso()),
    ).fetchone()
    weak_concepts = conn.execute(
        "SELECT related_concepts FROM mistakes WHERE project_id = ? AND resolved = 0 ORDER BY id DESC LIMIT 30",
        (project_id,),
    ).fetchall()
    counts: dict[str, int] = {}
    for row in weak_concepts:
        for concept in json_loads(row["related_concepts"], []):
            counts[str(concept)] = counts.get(str(concept), 0) + 1
    weak = sorted(counts.items(), key=lambda item: item[1], reverse=True)[:5]
    notes = conn.execute(
        "SELECT id, title, kind, updated_at FROM notes WHERE project_id = ? ORDER BY updated_at DESC LIMIT 3",
        (project_id,),
    ).fetchall()
    next_lesson = conn.execute(
        "SELECT l.id, l.title, l.module_id FROM lessons l JOIN modules m ON m.id = l.module_id "
        "JOIN curricula c ON c.id = m.curriculum_id AND c.active = 1 "
        "WHERE l.project_id = ? AND l.status != 'completed' ORDER BY m.order_index, l.order_index LIMIT 1",
        (project_id,),
    ).fetchone()
    return {
        "project": project,
        "stats": stats,
        "active_module": dict(active_module) if active_module else None,
        "upcoming_reviews": {"count": upcoming["count"] or 0, "next_due": upcoming["next_due"]},
        "weak_concepts": [{"concept": concept, "count": count} for concept, count in weak],
        "recent_notes": [dict(note) for note in notes],
        "next_lesson": dict(next_lesson) if next_lesson else None,
        "feasibility": feasibility(
            start_level=project["start_level"],
            target_level=project["target_level"],
            deadline=project["deadline"],
            weekly_minutes=project["weekly_minutes"],
        ),
        "today": date.today().isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def link_projects(conn: sqlite3.Connection, project_id: int, linked_project_id: int, note: str = "") -> None:
    if project_id == linked_project_id:
        raise ProjectError("A project cannot link to itself")
    get_project(conn, project_id)
    get_project(conn, linked_project_id)
    conn.execute(
        "INSERT OR IGNORE INTO project_links(project_id, linked_project_id, note, created_at) VALUES(?,?,?,?)",
        (project_id, linked_project_id, note, now_iso()),
    )
    conn.commit()


def unlink_projects(conn: sqlite3.Connection, project_id: int, linked_project_id: int) -> None:
    conn.execute(
        "DELETE FROM project_links WHERE (project_id = ? AND linked_project_id = ?) "
        "OR (project_id = ? AND linked_project_id = ?)",
        (project_id, linked_project_id, linked_project_id, project_id),
    )
    conn.commit()


def list_links(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT p.id, p.name, l.note FROM project_links l JOIN projects p "
        "ON p.id = CASE WHEN l.project_id = ? THEN l.linked_project_id ELSE l.project_id END "
        "WHERE l.project_id = ? OR l.linked_project_id = ?",
        (project_id, project_id, project_id),
    ).fetchall()
    return [dict(row) for row in rows]


def serialize_project(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    project = get_project(conn, project_id)
    project["stats"] = project_stats(conn, project_id)
    project["links"] = list_links(conn, project_id)
    return project


def snapshot_for_prompt(conn: sqlite3.Connection, project_id: int) -> str:
    project = get_project(conn, project_id)
    stats = project_stats(conn, project_id)
    module = conn.execute(
        "SELECT title, status, mastery FROM modules WHERE project_id = ? AND status != 'completed' ORDER BY order_index LIMIT 1",
        (project_id,),
    ).fetchone()
    lines = [
        f"Project: {project['name']}",
        f"Objective: {project['objective'] or project['description'] or 'not defined'}",
        f"Level: {project['start_level'] or 'unknown'} -> {project['target_level'] or 'unknown'}"
        + (f", deadline {project['deadline']}" if project["deadline"] else ""),
        f"Progress: {stats['lessons_completed']}/{stats['lessons_total']} lessons, "
        f"module mastery estimate {stats['mastery']:.0%}, {stats['cards_due']} cards due, "
        f"{stats['mistakes_open']} open mistakes.",
    ]
    if module:
        lines.append(f"Current module: {module['title']} ({module['status']}).")
    return "\n".join(lines)


__all__ = [
    "NotFound", "ProjectError", "context_panel", "create_project", "feasibility", "get_project",
    "link_projects", "list_links", "list_projects", "project_stats", "serialize_project",
    "snapshot_for_prompt", "unlink_projects", "update_project",
]
