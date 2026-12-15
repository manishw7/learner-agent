"""Gamification: XP, levels, streaks, activity days and achievements.

XP is awarded for meaningful learning events (reviews, independent practice,
assessments, corrected mistakes), never for chat volume.
"""
from __future__ import annotations

import math
import sqlite3
from datetime import date, timedelta
from typing import Any

from ..db import now_iso


def _today() -> str:
    return date.today().isoformat()


def mark_activity(conn: sqlite3.Connection, *, reviews: int = 0, practice: int = 0, minutes: int = 0) -> None:
    conn.execute(
        "INSERT INTO activity_days(day, reviews, practice, minutes) VALUES(?,?,?,?) "
        "ON CONFLICT(day) DO UPDATE SET reviews = reviews + excluded.reviews, "
        "practice = practice + excluded.practice, minutes = minutes + excluded.minutes",
        (_today(), reviews, practice, minutes),
    )


def award(conn: sqlite3.Connection, project_id: int | None, kind: str, amount: int, reason: str) -> None:
    if amount <= 0:
        return
    conn.execute(
        "INSERT INTO xp_events(project_id, kind, amount, reason, created_at) VALUES(?,?,?,?,?)",
        (project_id, kind, amount, reason, now_iso()),
    )


def level_for_xp(xp: int) -> dict[str, Any]:
    level = int(math.isqrt(max(xp, 0) // 50)) + 1
    floor_xp = 50 * (level - 1) ** 2
    next_xp = 50 * level**2
    return {
        "level": level,
        "xp": xp,
        "level_floor": floor_xp,
        "next_level_at": next_xp,
        "progress": round((xp - floor_xp) / max(1, next_xp - floor_xp), 3),
    }


def current_streak(conn: sqlite3.Connection) -> int:
    rows = conn.execute("SELECT day FROM activity_days ORDER BY day DESC").fetchall()
    active = {row["day"] for row in rows}
    streak = 0
    cursor = date.today()
    if cursor.isoformat() not in active:
        cursor -= timedelta(days=1)  # a day is not lost until it is fully missed
    while cursor.isoformat() in active:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def _count(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> int:
    row = conn.execute(sql, params).fetchone()
    return int(row[0] or 0)


def achievements(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    reviews = _count(conn, "SELECT COUNT(*) FROM reviews")
    projects = _count(conn, "SELECT COUNT(*) FROM projects")
    resolved = _count(conn, "SELECT COUNT(*) FROM mistakes WHERE resolved = 1")
    assessments = _count(conn, "SELECT COUNT(*) FROM assessments WHERE independent = 1")
    simulations = _count(conn, "SELECT COUNT(*) FROM simulation_attempts")
    streak = current_streak(conn)
    definitions = [
        ("first_project", "First step", "Create your first learning project", projects >= 1),
        ("first_review", "Recall begins", "Complete your first spaced review", reviews >= 1),
        ("reviews_50", "Fifty reps", "Complete 50 spaced reviews", reviews >= 50),
        ("reviews_250", "Retention builder", "Complete 250 spaced reviews", reviews >= 250),
        ("mistakes_fixed", "Error detective", "Resolve 5 recorded mistakes", resolved >= 5),
        ("independent", "Standing alone", "Pass an independent assessment", assessments >= 1),
        ("simulator", "Decision maker", "Finish a real-world simulation", simulations >= 1),
        ("streak_7", "Week in motion", "Learn 7 days in a row", streak >= 7),
    ]
    return [{"id": key, "title": title, "description": desc, "unlocked": bool(done)} for key, title, desc, done in definitions]


def summary(conn: sqlite3.Connection) -> dict[str, Any]:
    xp = _count(conn, "SELECT COALESCE(SUM(amount),0) FROM xp_events")
    reviews = _count(conn, "SELECT COUNT(*) FROM reviews")
    today = conn.execute("SELECT * FROM activity_days WHERE day = ?", (_today(),)).fetchone()
    activity = conn.execute(
        "SELECT day, reviews, practice, minutes FROM activity_days ORDER BY day DESC LIMIT 14"
    ).fetchall()
    return {
        **level_for_xp(xp),
        "streak": current_streak(conn),
        "reviews_total": reviews,
        "today": dict(today) if today else {"day": _today(), "reviews": 0, "practice": 0, "minutes": 0},
        "activity": [dict(row) for row in activity],
        "achievements": achievements(conn),
    }
