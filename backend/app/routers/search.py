"""Global search for the command palette."""
from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from ..deps import Db
from ..services.memory import _fts_query

router = APIRouter(prefix="/api", tags=["search"])


def _like(query: str) -> str:
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _rows(conn: sqlite3.Connection, sql: str, params: tuple) -> list[sqlite3.Row]:
    return conn.execute(sql, params).fetchall()


@router.get("/search")
def search(conn: Db, q: str = Query(..., min_length=1, max_length=200), limit: int = Query(10, ge=1, le=30)) -> dict:
    like = _like(q)
    results: list[dict[str, Any]] = []

    for row in _rows(conn, "SELECT id, name, objective FROM projects WHERE name LIKE ? ESCAPE '\\' OR objective LIKE ? ESCAPE '\\' LIMIT 4", (like, like)):
        results.append({
            "type": "project", "id": row["id"], "title": row["name"],
            "subtitle": row["objective"][:120], "project_id": row["id"], "path": f"/projects/{row['id']}",
        })

    for row in _rows(
        conn,
        "SELECT l.id, l.title, l.summary, l.project_id, p.name AS project_name FROM lessons l "
        "JOIN projects p ON p.id = l.project_id WHERE l.title LIKE ? ESCAPE '\\' OR l.summary LIKE ? ESCAPE '\\' LIMIT 5",
        (like, like),
    ):
        results.append({
            "type": "lesson", "id": row["id"], "title": row["title"],
            "subtitle": f"{row['project_name']} · {row['summary'][:80]}", "project_id": row["project_id"],
            "path": f"/projects/{row['project_id']}/curriculum?lesson={row['id']}",
        })

    for row in _rows(
        conn,
        "SELECT n.id, n.title, n.kind, n.project_id, p.name AS project_name FROM notes n "
        "JOIN projects p ON p.id = n.project_id WHERE n.title LIKE ? ESCAPE '\\' OR n.content LIKE ? ESCAPE '\\' LIMIT 4",
        (like, like),
    ):
        results.append({
            "type": "note", "id": row["id"], "title": row["title"],
            "subtitle": f"{row['project_name']} · {row['kind']}", "project_id": row["project_id"],
            "path": f"/projects/{row['project_id']}/library",
        })

    for row in _rows(
        conn,
        "SELECT f.id, f.front, f.project_id, p.name AS project_name FROM flashcards f "
        "JOIN projects p ON p.id = f.project_id WHERE f.front LIKE ? ESCAPE '\\' LIMIT 4",
        (like,),
    ):
        results.append({
            "type": "flashcard", "id": row["id"], "title": row["front"][:100],
            "subtitle": f"{row['project_name']} · card", "project_id": row["project_id"],
            "path": f"/projects/{row['project_id']}/flashcards",
        })

    for row in _rows(
        conn,
        "SELECT d.id, d.title, d.project_id, p.name AS project_name FROM documents d "
        "JOIN projects p ON p.id = d.project_id WHERE d.title LIKE ? ESCAPE '\\' OR d.filename LIKE ? ESCAPE '\\' LIMIT 4",
        (like, like),
    ):
        results.append({
            "type": "document", "id": row["id"], "title": row["title"],
            "subtitle": f"{row['project_name']} · library", "project_id": row["project_id"],
            "path": f"/projects/{row['project_id']}/library",
        })

    for row in _rows(
        conn,
        "SELECT m.id, m.task, m.project_id, p.name AS project_name FROM mistakes m "
        "JOIN projects p ON p.id = m.project_id WHERE m.task LIKE ? ESCAPE '\\' OR m.correct_explanation LIKE ? ESCAPE '\\' LIMIT 4",
        (like, like),
    ):
        results.append({
            "type": "mistake", "id": row["id"], "title": row["task"][:100],
            "subtitle": f"{row['project_name']} · mistake journal", "project_id": row["project_id"],
            "path": f"/projects/{row['project_id']}/mistakes",
        })

    fts = _fts_query(q)
    if fts:
        try:
            for row in _rows(
                conn,
                "SELECT m.id, m.content, m.layer, m.project_id FROM memory_fts "
                "JOIN memories m ON m.id = memory_fts.rowid WHERE memory_fts MATCH ? LIMIT 4",
                (fts,),
            ):
                results.append({
                    "type": "memory", "id": row["id"], "title": row["content"][:100],
                    "subtitle": f"{row['layer']} memory", "project_id": row["project_id"],
                    "path": f"/memory?project_id={row['project_id'] or ''}",
                })
        except sqlite3.OperationalError:
            pass

    return {"query": q, "results": results[:limit], "total": len(results)}
