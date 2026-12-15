"""Mistake memory: capture, correct, revisit, export and pattern detection."""
from __future__ import annotations

import csv
import io
import json
import sqlite3
from datetime import date, timedelta
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import memory


def record_mistake(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    task: str,
    learner_answer: str = "",
    confidence: float | None = None,
    reasoning: str = "",
    correct_explanation: str = "",
    hint_level: int = 0,
    error_category: str = "conceptual",
    related_concepts: list[str] | None = None,
    retest_question: str = "",
    source: str = "teaching",
) -> int:
    stamp = now_iso()
    review_date = (date.today() + timedelta(days=1)).isoformat()
    concepts = [c for c in (related_concepts or []) if c]
    retest = retest_question or f"Reattempt without help: {task[:240]}"
    cursor = conn.execute(
        "INSERT INTO mistakes(project_id, task, learner_answer, confidence, reasoning, correct_explanation, "
        "hint_level, error_category, related_concepts, retest_question, review_date, source, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            project_id, task.strip(), learner_answer.strip(), confidence, reasoning.strip(),
            correct_explanation.strip(), max(0, min(4, hint_level)), error_category, json_dumps(concepts),
            retest, review_date, source, stamp, stamp,
        ),
    )
    mistake_id = int(cursor.lastrowid)
    memory.add_memory(
        conn,
        project_id=project_id,
        layer="mistake",
        content=(
            f"Mistake in '{task[:200]}'. Learner answered: {learner_answer[:200] or 'n/a'}. "
            f"Correction: {correct_explanation[:300] or 'not recorded'}. Category: {error_category}."
        ),
        importance=0.85,
        source="mistake",
        meta={"mistake_id": mistake_id, "concepts": concepts},
    )
    conn.commit()
    return mistake_id


def list_mistakes(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    resolved: bool | None = None,
    category: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    clauses = ["project_id = ?"]
    params: list[Any] = [project_id]
    if resolved is not None:
        clauses.append("resolved = ?")
        params.append(1 if resolved else 0)
    if category:
        clauses.append("error_category = ?")
        params.append(category)
    params.append(limit)
    rows = conn.execute(
        f"SELECT * FROM mistakes WHERE {' AND '.join(clauses)} ORDER BY resolved ASC, created_at DESC LIMIT ?",
        params,
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["related_concepts"] = json_loads(item["related_concepts"], [])
        result.append(item)
    return result


def get_mistake(conn: sqlite3.Connection, mistake_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM mistakes WHERE id = ?", (mistake_id,)).fetchone()
    if not row:
        return None
    item = dict(row)
    item["related_concepts"] = json_loads(item["related_concepts"], [])
    return item


def update_mistake(conn: sqlite3.Connection, mistake_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
    current = get_mistake(conn, mistake_id)
    if not current:
        return None
    allowed = {"correct_explanation", "retest_question", "error_category", "related_concepts", "resolution_note", "resolved", "review_date"}
    updates = {key: value for key, value in fields.items() if key in allowed and value is not None}
    if "related_concepts" in updates:
        updates["related_concepts"] = json_dumps(updates["related_concepts"])
    if "resolved" in updates:
        updates["resolved"] = 1 if updates["resolved"] else 0
    if not updates:
        return current
    updates["updated_at"] = now_iso()
    assignments = ", ".join(f"{key} = ?" for key in updates)
    conn.execute(f"UPDATE mistakes SET {assignments} WHERE id = ?", [*updates.values(), mistake_id])
    conn.commit()
    if updates.get("resolved") == 1:
        memory.add_memory(
            conn,
            project_id=current["project_id"],
            layer="procedural",
            content=f"Learner resolved a mistake about '{current['task'][:140]}'. Correction they can now use: {current['correct_explanation'][:240]}",
            importance=0.7,
            source="mistake",
        )
    return get_mistake(conn, mistake_id)


def delete_mistake(conn: sqlite3.Connection, mistake_id: int) -> bool:
    cursor = conn.execute("DELETE FROM mistakes WHERE id = ?", (mistake_id,))
    conn.commit()
    return cursor.rowcount > 0


def patterns(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM mistakes WHERE project_id = ? ORDER BY created_at DESC LIMIT 300", (project_id,)
    ).fetchall()
    categories: dict[str, dict[str, Any]] = {}
    concepts: dict[str, int] = {}
    for row in rows:
        category = row["error_category"] or "unclassified"
        entry = categories.setdefault(category, {"category": category, "count": 0, "open": 0, "examples": []})
        entry["count"] += 1
        if not row["resolved"]:
            entry["open"] += 1
        if len(entry["examples"]) < 2:
            entry["examples"].append(row["task"][:160])
        for concept in json_loads(row["related_concepts"], []):
            concepts[str(concept)] = concepts.get(str(concept), 0) + 1
    pattern_list = sorted(categories.values(), key=lambda item: item["count"], reverse=True)
    for entry in pattern_list:
        entry["summary"] = f"{entry['count']} recorded mistake(s) in '{entry['category']}', {entry['open']} still open."
    concept_list = [
        {"concept": concept, "count": count}
        for concept, count in sorted(concepts.items(), key=lambda item: item[1], reverse=True)[:10]
    ]
    return pattern_list + [{"category": "concepts", "concepts": concept_list}] if concept_list else pattern_list


def export_csv(conn: sqlite3.Connection, project_id: int) -> str:
    rows = list_mistakes(conn, project_id, limit=10_000)
    buffer = io.StringIO()
    fields = ["id", "task", "learner_answer", "confidence", "correct_explanation", "hint_level",
              "error_category", "retest_question", "resolved", "review_date", "created_at"]
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def export_json(conn: sqlite3.Connection, project_id: int) -> str:
    return json.dumps(list_mistakes(conn, project_id, limit=10_000), ensure_ascii=False, indent=2)
