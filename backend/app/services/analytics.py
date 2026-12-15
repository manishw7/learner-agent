"""Learning analytics computed in Python.

Metrics are explicitly labelled so the UI never confuses self-reported
confidence, observed accuracy, AI-estimated understanding and independently
verified performance.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from typing import Any

from . import flashcards, mistakes, project, xp


def _series(days: int) -> list[str]:
    today = date.today()
    return [(today - timedelta(days=offset)).isoformat() for offset in range(days - 1, -1, -1)]


def _per_day(rows: list[sqlite3.Row], days: int, value_key: str) -> list[dict[str, Any]]:
    by_day = {row["day"]: row[value_key] for row in rows}
    return [{"day": day, "value": round(float(by_day.get(day) or 0), 3)} for day in _series(days)]


def calibration(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT confidence, outcome FROM diagnostic_items WHERE project_id = ? AND confidence IS NOT NULL AND outcome IS NOT NULL",
        (project_id,),
    ).fetchall()
    buckets = []
    success_map = {"independent": 1.0, "with_hint": 0.5, "unsolved": 0.0}
    for index in range(5):
        low, high = index / 5, (index + 1) / 5
        bucket = [row for row in rows if low <= float(row["confidence"]) < high or (index == 4 and float(row["confidence"]) == 1.0)]
        if not bucket:
            continue
        mean_conf = sum(float(row["confidence"]) for row in bucket) / len(bucket)
        success = sum(success_map.get(row["outcome"], 0.0) for row in bucket) / len(bucket)
        buckets.append({
            "range": f"{int(low * 100)}-{int(high * 100)}%",
            "count": len(bucket),
            "mean_confidence": round(mean_conf, 2),
            "observed_success": round(success, 2),
            "gap": round(mean_conf - success, 2),
        })
    gap = None
    if rows:
        mean_conf = sum(float(row["confidence"]) for row in rows) / len(rows)
        mean_success = sum(success_map.get(row["outcome"], 0.0) for row in rows) / len(rows)
        gap = round(mean_conf - mean_success, 2)
    return {
        "label": "self_reported vs observed",
        "items": len(rows),
        "buckets": buckets,
        "overall_gap": gap,
        "interpretation": (
            "Positive gap means confidence is higher than performance (overconfidence)."
            if gap is not None else "No confidence data yet."
        ),
    }


def project_analytics(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    proj = project.get_project(conn, project_id)
    stats = project.project_stats(conn, project_id)
    days = 14
    since = (date.today() - timedelta(days=days - 1)).isoformat()
    review_rows = conn.execute(
        "SELECT substr(reviewed_at, 1, 10) AS day, COUNT(*) AS value FROM reviews "
        "WHERE project_id = ? AND reviewed_at >= ? GROUP BY day ORDER BY day",
        (project_id, since),
    ).fetchall()
    attempt_rows = conn.execute(
        "SELECT substr(created_at, 1, 10) AS day, AVG(score) AS value FROM attempts "
        "WHERE project_id = ? AND created_at >= ? GROUP BY day ORDER BY day",
        (project_id, since),
    ).fetchall()
    score_rows = conn.execute(
        "SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS value FROM attempts "
        "WHERE project_id = ? AND created_at >= ? GROUP BY day ORDER BY day",
        (project_id, since),
    ).fetchall()
    sessions = conn.execute(
        "SELECT COUNT(*) AS count, COALESCE(SUM((julianday(ended_at) - julianday(started_at)) * 1440), 0) AS minutes "
        "FROM sessions WHERE project_id = ? AND ended_at IS NOT NULL",
        (project_id,),
    ).fetchone()
    message_count = conn.execute(
        "SELECT COUNT(*) FROM messages WHERE project_id = ? AND role IN ('user','assistant')", (project_id,)
    ).fetchone()[0]
    hint_stats = conn.execute(
        "SELECT COUNT(*) AS total, AVG(hint_level) AS avg_hint, SUM(hint_level > 0) AS hinted FROM attempts WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    mistake_rows = conn.execute(
        "SELECT error_category, COUNT(*) AS count, SUM(resolved = 0) AS open FROM mistakes "
        "WHERE project_id = ? GROUP BY error_category ORDER BY count DESC",
        (project_id,),
    ).fetchall()
    module_rows = conn.execute(
        "SELECT m.id, m.title, m.status, m.mastery, m.mastery_source, "
        "(SELECT COUNT(*) FROM lessons l WHERE l.module_id = m.id) AS lessons_total, "
        "(SELECT COUNT(*) FROM lessons l WHERE l.module_id = m.id AND l.status = 'completed') AS lessons_done "
        "FROM modules m WHERE m.project_id = ? ORDER BY m.order_index",
        (project_id,),
    ).fetchall()
    assessment = conn.execute(
        "SELECT COUNT(*) AS count, AVG(score) AS avg_score FROM assessments WHERE project_id = ? AND independent = 1",
        (project_id,),
    ).fetchone()
    queues = flashcards.queue_counts(conn, project_id)
    gamification = xp.summary(conn)
    return {
        "project": proj,
        "summary": stats,
        "labels": {
            "observed": "Accuracy from graded practice attempts",
            "self_reported": "Confidence entered by the learner",
            "ai_estimated": "Module mastery estimates from the model",
            "verified": "Independent assessment scores",
        },
        "reviews_per_day": _per_day(review_rows, days, "value"),
        "practice_accuracy_per_day": _per_day(attempt_rows, days, "value"),
        "practice_volume_per_day": _per_day(score_rows, days, "value"),
        "hint_dependence": {
            "attempts": hint_stats["total"] or 0,
            "average_hint_level": round(float(hint_stats["avg_hint"] or 0), 2),
            "share_with_hints": round((hint_stats["hinted"] or 0) / max(1, hint_stats["total"] or 0), 2),
        },
        "mistakes_by_category": [dict(row) for row in mistake_rows],
        "mistake_patterns": mistakes.patterns(conn, project_id),
        "mastery": [
            {
                **dict(row),
                "mastery": round(float(row["mastery"]), 3),
                "lessons_progress": f"{row['lessons_done']}/{row['lessons_total']}",
            }
            for row in module_rows
        ],
        "verified_assessments": {
            "count": assessment["count"] or 0,
            "average_score": round(float(assessment["avg_score"] or 0), 3),
        },
        "time": {
            "sessions": sessions["count"] or 0,
            "minutes": round(float(sessions["minutes"] or 0), 1),
            "messages": message_count,
        },
        "cards": queues,
        "calibration": calibration(conn, project_id),
        "gamification": gamification,
    }


def global_overview(conn: sqlite3.Connection) -> dict[str, Any]:
    projects = project.list_projects(conn)
    rows = []
    for proj in projects:
        stats = project.project_stats(conn, proj["id"])
        rows.append({"project": proj, **stats})
    activity = conn.execute("SELECT * FROM activity_days ORDER BY day DESC LIMIT 30").fetchall()
    return {
        "projects": rows,
        "project_count": len(rows),
        "totals": {
            "due_reviews": sum(row["cards_due"] for row in rows),
            "open_mistakes": sum(row["mistakes_open"] for row in rows),
            "lessons_completed": sum(row["lessons_completed"] for row in rows),
            "average_mastery": round(sum(row["mastery"] for row in rows) / len(rows), 3) if rows else 0,
        },
        "gamification": xp.summary(conn),
        "activity": [dict(row) for row in activity],
    }
