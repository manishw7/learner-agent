"""Proactive daily planner and dashboard recommendations.

Everything is computed from real recorded state. No progress or review history
is ever invented. Plans are recalculated on demand and after learning events.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timezone
from typing import Any

from ..db import now_iso
from . import flashcards, project, xp


def _project_signals(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    proj = project.get_project(conn, project_id)
    stats = project.project_stats(conn, project_id)
    queues = flashcards.queue_counts(conn, project_id)
    next_lesson = conn.execute(
        "SELECT l.id, l.title, l.module_id, m.title AS module_title FROM lessons l "
        "JOIN modules m ON m.id = l.module_id JOIN curricula c ON c.id = m.curriculum_id AND c.active = 1 "
        "WHERE l.project_id = ? AND l.status != 'completed' "
        "ORDER BY m.order_index, l.order_index LIMIT 1",
        (project_id,),
    ).fetchone()
    open_mistake = conn.execute(
        "SELECT id, task, retest_question, review_date, error_category FROM mistakes "
        "WHERE project_id = ? AND resolved = 0 ORDER BY COALESCE(review_date, '9999') ASC, id DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    modules = conn.execute(
        "SELECT COUNT(*) FROM modules m JOIN curricula c ON c.id = m.curriculum_id AND c.active = 1 "
        "WHERE m.project_id = ?", (project_id,)
    ).fetchone()[0]
    diagnostic = conn.execute(
        "SELECT id, status FROM diagnostic_runs WHERE project_id = ? ORDER BY id DESC LIMIT 1", (project_id,)
    ).fetchone()
    attempts = conn.execute("SELECT COUNT(*) FROM attempts WHERE project_id = ?", (project_id,)).fetchone()[0]
    verified = conn.execute(
        "SELECT COUNT(*) FROM assessments WHERE project_id = ? AND independent = 1", (project_id,)
    ).fetchone()[0]
    days_left = None
    on_track = None
    if proj["deadline"]:
        days_left = (date.fromisoformat(proj["deadline"]) - date.today()).days
        created = datetime.fromisoformat(proj["created_at"]).date()
        total_days = max(1, (date.fromisoformat(proj["deadline"]) - created).days)
        elapsed = (date.today() - created).days
        expected = min(1.0, max(0.0, elapsed / total_days))
        on_track = stats["progress_pct"] / 100 >= expected * 0.8 if expected > 0.05 else True
    return {
        "project": proj,
        "stats": stats,
        "queues": queues,
        "next_lesson": dict(next_lesson) if next_lesson else None,
        "open_mistake": dict(open_mistake) if open_mistake else None,
        "modules": modules,
        "diagnostic": dict(diagnostic) if diagnostic else None,
        "attempts": attempts,
        "verified_assessments": verified,
        "days_left": days_left,
        "on_track": on_track,
    }


def _candidates(signals: dict[str, Any]) -> list[dict[str, Any]]:
    project_id = signals["project"]["id"]
    candidates: list[dict[str, Any]] = []
    queues = signals["queues"]
    if queues["due"] > 0:
        candidates.append({
            "type": "review",
            "project_id": project_id,
            "title": f"Review {queues['due']} due card{'s' if queues['due'] != 1 else ''}",
            "reason": (
                f"{queues['due']} card(s) are due now"
                + (f", {queues['overdue']} overdue" if queues["overdue"] else "")
                + ". Reviews protect what you already learned."
            ),
            "priority": 100 + (10 if queues["overdue"] else 0),
            "minutes_per_unit": 1.2,
            "units": min(queues["due"], 60),
            "path": f"/projects/{project_id}/flashcards",
        })
    if signals["modules"] == 0:
        candidates.append({
            "type": "curriculum",
            "project_id": project_id,
            "title": "Create your learning roadmap",
            "reason": "This project has no curriculum yet. A roadmap turns the objective into modules and lessons.",
            "priority": 92,
            "estimated_minutes": 3,
            "path": f"/projects/{project_id}/curriculum",
        })
    if signals["diagnostic"] is None and signals["modules"] == 0:
        candidates.append({
            "type": "diagnostic",
            "project_id": project_id,
            "title": "Run a short diagnostic",
            "reason": "A diagnostic finds what you already know so the plan can skip mastered material.",
            "priority": 88,
            "estimated_minutes": 20,
            "path": f"/projects/{project_id}/curriculum",
        })
    if signals["open_mistake"]:
        mistake = signals["open_mistake"]
        candidates.append({
            "type": "mistake_retest",
            "project_id": project_id,
            "title": f"Revisit: {mistake['task'][:70]}",
            "reason": "An unresolved mistake is waiting. Retesting it is the most direct way to fix the gap.",
            "priority": 86,
            "estimated_minutes": 5,
            "path": f"/projects/{project_id}/mistakes",
            "mistake_id": mistake["id"],
        })
    if signals["next_lesson"]:
        lesson = signals["next_lesson"]
        candidates.append({
            "type": "lesson",
            "project_id": project_id,
            "title": f"Continue: {lesson['title']}",
            "reason": f"Next unfinished lesson in '{lesson['module_title']}'.",
            "priority": 72 if queues["due"] else 95,
            "estimated_minutes": 15,
            "path": f"/projects/{project_id}/teach?lesson={lesson['id']}",
            "lesson_id": lesson["id"],
        })
    if signals["stats"]["lessons_completed"] >= 1 and signals["attempts"] == 0:
        candidates.append({
            "type": "practice",
            "project_id": project_id,
            "title": "Try one practice exercise",
            "reason": "You have completed a lesson but have not practised yet. Practice exposes gaps that reading hides.",
            "priority": 64,
            "estimated_minutes": 10,
            "path": f"/projects/{project_id}/practice",
        })
    if signals["stats"]["mastery"] >= 0.7 and signals["verified_assessments"] == 0:
        candidates.append({
            "type": "assessment",
            "project_id": project_id,
            "title": "Take an independent assessment",
            "reason": "Estimated mastery is high but no independent assessment has verified it yet.",
            "priority": 66,
            "estimated_minutes": 15,
            "path": f"/projects/{project_id}/practice",
        })
    return candidates


def today_plan(conn: sqlite3.Connection, *, project_id: int | None = None, minutes: int = 30) -> dict[str, Any]:
    minutes = max(5, min(minutes, 480))
    if project_id is not None:
        project_ids = [project_id]
    else:
        project_ids = [p["id"] for p in project.list_projects(conn)]
    all_candidates: list[dict[str, Any]] = []
    signals_by_project = {}
    for pid in project_ids:
        signals = _project_signals(conn, pid)
        signals_by_project[pid] = signals
        all_candidates.extend(_candidates(signals))
    all_candidates.sort(key=lambda item: item["priority"], reverse=True)

    remaining = float(minutes)
    items: list[dict[str, Any]] = []
    seen_types: set[tuple[str, int]] = set()
    unfit: list[dict[str, Any]] = []
    for candidate in all_candidates:
        if remaining <= 0:
            break
        key = (candidate["type"], candidate["project_id"])
        if key in seen_types:
            continue
        if candidate["type"] == "review":
            per = candidate["minutes_per_unit"]
            count = int(min(remaining // per, candidate["units"]))
            if count < 1:
                unfit.append({"title": candidate["title"], "minutes": per})
                continue
            cost = round(count * per, 1)
            item = {**candidate, "card_count": count, "estimated_minutes": cost,
                    "title": f"Review {count} due card{'s' if count != 1 else ''}"}
        else:
            cost = float(candidate["estimated_minutes"])
            if cost > remaining:
                unfit.append({"title": candidate["title"], "minutes": cost})
                continue
            item = {**candidate, "estimated_minutes": cost}
        remaining -= cost
        seen_types.add(key)
        item.pop("minutes_per_unit", None)
        item.pop("units", None)
        item.pop("priority", None)
        items.append(item)

    notes: list[str] = []
    if not project_ids:
        notes.append("No active learning projects yet. Create one to get a daily plan.")
    elif not items:
        notes.append("Nothing is due right now. Pick a project and start a new lesson, or add cards to review later.")
    elif unfit:
        smallest = min(unfit, key=lambda entry: entry["minutes"])
        notes.append(
            f"About {remaining:.0f} minutes remain, not enough for the next activity "
            f"({smallest['title']} · {smallest['minutes']:.0f} min). A longer session would unlock it."
        )
    return {
        "date": date.today().isoformat(),
        "minutes_requested": minutes,
        "minutes_planned": round(minutes - max(0, remaining), 1),
        "items": items,
        "notes": notes,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def dashboard(conn: sqlite3.Connection, minutes: int = 30) -> dict[str, Any]:
    projects = project.list_projects(conn)
    project_cards = []
    for proj in projects:
        stats = project.project_stats(conn, proj["id"])
        signals = _project_signals(conn, proj["id"])
        project_cards.append({
            "project": proj,
            "stats": stats,
            "due_reviews": signals["queues"]["due"],
            "days_left": signals["days_left"],
            "on_track": signals["on_track"],
            "next_lesson": signals["next_lesson"],
        })
    due_total = sum(item["due_reviews"] for item in project_cards)
    recent_sessions = conn.execute(
        "SELECT s.id, s.project_id, s.mode, s.title, s.started_at, s.ended_at, p.name AS project_name "
        "FROM sessions s JOIN projects p ON p.id = s.project_id ORDER BY s.id DESC LIMIT 5"
    ).fetchall()
    recent_mistakes = conn.execute(
        "SELECT m.id, m.project_id, m.task, m.error_category, m.created_at, p.name AS project_name "
        "FROM mistakes m JOIN projects p ON p.id = m.project_id ORDER BY m.id DESC LIMIT 5"
    ).fetchall()
    next_review = conn.execute(
        "SELECT MIN(due) FROM flashcards WHERE datetime(due) > datetime(?)", (now_iso(),)
    ).fetchone()[0]
    plan = today_plan(conn, minutes=minutes)
    return {
        "date": date.today().isoformat(),
        "minutes": minutes,
        "projects": project_cards,
        "due_reviews": due_total,
        "next_review_at": next_review,
        "plan": plan,
        "gamification": xp.summary(conn),
        "recent_sessions": [dict(row) for row in recent_sessions],
        "recent_mistakes": [dict(row) for row in recent_mistakes],
        "recommendations": plan["items"][:3],
    }


def project_signals(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    return _project_signals(conn, project_id)
