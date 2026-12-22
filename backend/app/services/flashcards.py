"""Spaced repetition: FSRS-6 scheduling owned by Python.

The official `fsrs` package performs the math; this module persists card state,
review logs, daily queues and portable exports. The LLM never computes dates.
"""
from __future__ import annotations

from ..errors import NotFoundError

import csv
import io
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from fsrs import Card, Rating, Scheduler, State

from ..db import json_dumps, json_loads, now_iso
from . import xp

SCHEDULER = Scheduler(
    desired_retention=0.9,
    enable_fuzzing=False,
    maximum_interval=3650,
)

STATE_NAMES = {State.Learning: "learning", State.Review: "review", State.Relearning: "relearning"}
XP_BY_RATING = {1: 0, 2: 1, 3: 3, 4: 4}


class FlashcardError(ValueError):
    pass


def _parse_dt(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _state_name(card: Card) -> str:
    return STATE_NAMES.get(card.state, "learning")


def serialize_card(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["tags"] = json_loads(data.get("tags"), [])
    data.pop("fsrs", None)
    return data


def create_card(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    front: str,
    back: str,
    card_type: str = "basic",
    source: str = "manual",
    source_id: int | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    front = (front or "").strip()
    back = (back or "").strip()
    if not front or not back:
        raise FlashcardError("A flashcard needs both a front and a back")
    card = Card()
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO flashcards(project_id, front, back, card_type, source, source_id, tags, fsrs, due, state, "
        "stability, difficulty, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            project_id, front, back, card_type, source, source_id, json_dumps(tags or []),
            json_dumps(card.to_dict()), card.due.isoformat(timespec="seconds"), _state_name(card),
            card.stability, card.difficulty, stamp, stamp,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM flashcards WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return serialize_card(row)


def get_card(conn: sqlite3.Connection, card_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
    if not row:
        raise NotFoundError("Flashcard not found")
    return serialize_card(row)


def list_cards(conn: sqlite3.Connection, project_id: int, limit: int = 500) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM flashcards WHERE project_id = ? ORDER BY due ASC, id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [serialize_card(row) for row in rows]


def due_queue(conn: sqlite3.Connection, project_id: int, limit: int = 50) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM flashcards WHERE project_id = ? AND datetime(due) <= datetime(?) ORDER BY datetime(due) ASC LIMIT ?",
        (project_id, now_iso(), limit),
    ).fetchall()
    return [serialize_card(row) for row in rows]


def queue_counts(conn: sqlite3.Connection, project_id: int | None = None) -> dict[str, int]:
    now = now_iso()
    clause = "WHERE project_id = ?" if project_id is not None else ""
    params: tuple = (project_id,) if project_id is not None else ()
    row = conn.execute(
        f"SELECT COUNT(*) AS total, "
        f"SUM(datetime(due) <= datetime(?)) AS due, "
        f"SUM(datetime(due) < datetime(?)) AS past_due, "
        f"SUM(state IN ('learning','relearning')) AS learning, "
        f"SUM(state = 'review' AND stability >= 21) AS mature, "
        f"SUM(reps = 0) AS new FROM flashcards {clause}",
        (now, now, *params),
    ).fetchone()
    day_ago = datetime.now(timezone.utc).timestamp() - 86400
    overdue = conn.execute(
        f"SELECT COUNT(*) FROM flashcards {clause} {'AND' if clause else 'WHERE'} datetime(due) < datetime(?)",
        (*params, datetime.fromtimestamp(day_ago, tz=timezone.utc).isoformat()),
    ).fetchone()[0]
    return {
        "total": row["total"] or 0,
        "due": row["due"] or 0,
        "overdue": overdue or 0,
        "learning": row["learning"] or 0,
        "mature": row["mature"] or 0,
        "new": row["new"] or 0,
    }


def review(conn: sqlite3.Connection, card_id: int, rating: int) -> dict[str, Any]:
    if rating not in (1, 2, 3, 4):
        raise FlashcardError("Rating must be 1 (Again), 2 (Hard), 3 (Good) or 4 (Easy)")
    row = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
    if not row:
        raise NotFoundError("Flashcard not found")
    stored = json_loads(row["fsrs"], {})
    card = Card.from_dict(stored) if stored else Card()
    state_before = _state_name(card)
    reviewed_at = datetime.now(timezone.utc)
    new_card, log = SCHEDULER.review_card(card, Rating(rating), review_datetime=reviewed_at)
    state_after = _state_name(new_card)
    lapses = row["lapses"] + (1 if rating == 1 and state_before == "review" else 0)
    interval_days = (new_card.due - reviewed_at).total_seconds() / 86400
    conn.execute(
        "UPDATE flashcards SET fsrs = ?, due = ?, state = ?, reps = reps + 1, lapses = ?, stability = ?, "
        "difficulty = ?, last_review = ?, updated_at = ? WHERE id = ?",
        (
            json_dumps(new_card.to_dict()), new_card.due.isoformat(timespec="seconds"), state_after, lapses,
            new_card.stability, new_card.difficulty, reviewed_at.isoformat(timespec="seconds"),
            reviewed_at.isoformat(timespec="seconds"), card_id,
        ),
    )
    conn.execute(
        "INSERT INTO reviews(card_id, project_id, rating, reviewed_at, state_before, state_after, interval_days, "
        "stability, difficulty) VALUES(?,?,?,?,?,?,?,?,?)",
        (card_id, row["project_id"], rating, reviewed_at.isoformat(timespec="seconds"), state_before, state_after,
         interval_days, new_card.stability, new_card.difficulty),
    )
    xp.award(conn, row["project_id"], "review", XP_BY_RATING[rating], f"Reviewed a card ({state_after})")
    xp.mark_activity(conn, reviews=1)
    conn.commit()
    from . import mastery

    try:
        mastery.record_review_evidence(conn, card_id, rating)
    except ValueError:
        pass
    updated = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
    return {
        **serialize_card(updated),
        "rating": rating,
        "interval_days": round(interval_days, 4),
        "state_before": state_before,
        "state_after": state_after,
    }


def update_card(conn: sqlite3.Connection, card_id: int, front: str | None, back: str | None, tags: list[str] | None) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
    if not row:
        raise NotFoundError("Flashcard not found")
    conn.execute(
        "UPDATE flashcards SET front = ?, back = ?, tags = ?, updated_at = ? WHERE id = ?",
        (
            (front or row["front"]).strip(),
            (back or row["back"]).strip(),
            json_dumps(tags) if tags is not None else row["tags"],
            now_iso(),
            card_id,
        ),
    )
    conn.commit()
    return get_card(conn, card_id)


def delete_card(conn: sqlite3.Connection, card_id: int) -> bool:
    cursor = conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))
    conn.commit()
    return cursor.rowcount > 0


def create_from_mistake(conn: sqlite3.Connection, mistake_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM mistakes WHERE id = ?", (mistake_id,)).fetchone()
    if not row:
        raise FlashcardError("Mistake not found")
    existing = conn.execute(
        "SELECT id FROM flashcards WHERE source = 'mistake' AND source_id = ?", (mistake_id,)
    ).fetchone()
    if existing:
        return get_card(conn, int(existing["id"]))
    front = row["retest_question"] or f"Reattempt: {row['task']}"
    back = row["correct_explanation"] or "No correction recorded yet."
    return create_card(
        conn,
        project_id=row["project_id"],
        front=front,
        back=back,
        card_type="mistake",
        source="mistake",
        source_id=mistake_id,
        tags=json_loads(row["related_concepts"], []) + [row["error_category"]],
    )


def export_cards(conn: sqlite3.Connection, project_id: int, fmt: str = "tsv") -> tuple[str, str]:
    rows = conn.execute(
        "SELECT front, back, tags FROM flashcards WHERE project_id = ? ORDER BY id", (project_id,)
    ).fetchall()
    if fmt == "json":
        payload = [{"front": r["front"], "back": r["back"], "tags": json_loads(r["tags"], [])} for r in rows]
        return json.dumps(payload, ensure_ascii=False, indent=2), "application/json"
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter="\t", quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    for row in rows:
        tags = " ".join(str(tag).replace(" ", "_") for tag in json_loads(row["tags"], []))
        writer.writerow([row["front"], row["back"], tags])
    return buffer.getvalue(), "text/tab-separated-values"


def review_history(conn: sqlite3.Connection, project_id: int, limit: int = 100) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT r.*, f.front FROM reviews r JOIN flashcards f ON f.id = r.card_id "
        "WHERE r.project_id = ? ORDER BY r.reviewed_at DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [dict(row) for row in rows]
