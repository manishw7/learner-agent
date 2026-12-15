"""Memory inspection and learner profile control."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from ..deps import Db
from ..services import memory

router = APIRouter(prefix="/api", tags=["memory"])


class MemoryCreate(BaseModel):
    project_id: int | None = None
    layer: Literal["learner", "project", "episodic", "semantic", "mistake", "procedural"] = "semantic"
    content: str = Field(..., min_length=2, max_length=8000)
    importance: float = Field(0.5, ge=0, le=1)


class MemoryUpdate(BaseModel):
    content: str | None = Field(None, min_length=2, max_length=8000)
    importance: float | None = Field(None, ge=0, le=1)


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(None, min_length=1, max_length=100)
    preferences: dict[str, Any] | None = None


@router.get("/memories")
def list_memories(
    conn: Db,
    project_id: int | None = None,
    layer: str | None = None,
    limit: int = 200,
    include_global: bool = True,
) -> dict:
    return {"memories": memory.list_memories(
        conn, project_id=project_id, layer=layer, limit=min(limit, 1000), include_global=include_global
    )}


@router.post("/memories", status_code=201)
def create_memory(conn: Db, payload: MemoryCreate) -> dict:
    memory_id = memory.add_memory(
        conn, project_id=payload.project_id, layer=payload.layer, content=payload.content,
        importance=payload.importance, source="manual",
    )
    return {"memory": memory.get_memory(conn, memory_id)}


@router.patch("/memories/{memory_id}")
def update_memory(conn: Db, memory_id: int, payload: MemoryUpdate) -> dict:
    updated = memory.update_memory(conn, memory_id, payload.content, payload.importance)
    if not updated:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"memory": updated}


@router.delete("/memories/{memory_id}")
def delete_memory(conn: Db, memory_id: int) -> dict:
    return {"deleted": memory.delete_memory(conn, memory_id)}


@router.get("/memories/export")
def export_memories(conn: Db, project_id: int | None = None) -> dict:
    memories = memory.list_memories(conn, project_id=project_id, limit=100_000, include_global=True)
    return {"exported_at": memory.now_iso(), "project_id": project_id, "memories": memories}


@router.get("/projects/{project_id}/memory/search")
def search_memories(
    conn: Db, project_id: int, q: str, limit: int = 6, include_links: bool = False
) -> dict:
    from ..services import project as project_service

    project_service.get_project(conn, project_id)
    results = memory.search(
        conn, project_id=project_id, query=q, limit=min(max(limit, 1), 20), include_links=include_links
    )
    return {
        "query": q,
        "results": [
            {
                "id": item["id"],
                "layer": item["layer"],
                "content": item["content"],
                "importance": item["importance"],
                "project_id": item["project_id"],
                "created_at": item["created_at"],
                "score": item["score"],
                "match": item["match"],
                "explain": item.get("explain"),
            }
            for item in results
        ],
    }


@router.get("/profile")
def get_profile(conn: Db) -> dict:
    return {"profile": memory.profile(conn)}


@router.get("/memories/{memory_id}/evidence")
def memory_evidence(conn: Db, memory_id: int) -> dict:
    item = memory.get_memory(conn, memory_id)
    if not item:
        raise HTTPException(status_code=404, detail="Memory not found")
    meta = item.get("meta") or {}
    links: list[dict[str, Any]] = []

    def link(kind: str, row: Any, title: str, detail: str, created: str | None, route: str | None = None) -> None:
        links.append({
            "type": kind, "id": row["id"] if row else None, "title": title[:300],
            "detail": detail[:800], "created_at": created, "route": route,
        })

    if meta.get("mistake_id"):
        row = conn.execute(
            "SELECT id, task, learner_answer, correct_explanation, created_at FROM mistakes WHERE id = ?",
            (int(meta["mistake_id"]),),
        ).fetchone()
        if row:
            link("mistake", row, row["task"], row["correct_explanation"], row["created_at"],
                 f"/projects/{item['project_id']}/mistakes" if item["project_id"] else None)
        for card in conn.execute(
            "SELECT id, front, state, due FROM flashcards WHERE source = 'mistake' AND source_id = ?",
            (int(meta["mistake_id"]),),
        ).fetchall():
            link("flashcard", card, card["front"], f"{card['state']} · due {card['due']}", None,
                 f"/projects/{item['project_id']}/flashcards" if item["project_id"] else None)
    if meta.get("session_id"):
        row = conn.execute(
            "SELECT id, title, summary, started_at FROM sessions WHERE id = ?", (int(meta["session_id"]),)
        ).fetchone()
        if row:
            link("session", row, row["title"], row["summary"] or "No summary recorded", row["started_at"],
                 f"/projects/{item['project_id']}/teach?session={row['id']}" if item["project_id"] else None)
    if meta.get("lesson_id"):
        row = conn.execute("SELECT id, title, summary FROM lessons WHERE id = ?", (int(meta["lesson_id"]),)).fetchone()
        if row:
            link("lesson", row, row["title"], row["summary"], None,
                 f"/projects/{item['project_id']}/curriculum?lesson={row['id']}" if item["project_id"] else None)
    if meta.get("note_id"):
        row = conn.execute("SELECT id, title, kind, created_at FROM notes WHERE id = ?", (int(meta["note_id"]),)).fetchone()
        if row:
            link("note", row, row["title"], row["kind"], row["created_at"],
                 f"/projects/{item['project_id']}/library" if item["project_id"] else None)

    origin = str(meta.get("origin") or "")
    if not origin:
        if item["source"] == "manual":
            origin = "user"
        elif item["source"] == "mistake":
            origin = "observation"
        elif item["source"] in {"session", "curriculum", "book", "mastery", "teacher"}:
            origin = "ai_synthesis"
        else:
            origin = "system"
    labels = {
        "user": "Written by you",
        "observation": "Direct observation from a learning event",
        "ai_synthesis": "AI-generated synthesis, not a direct observation",
        "system": "System record",
    }
    return {
        "memory": item,
        "origin": origin,
        "origin_label": labels.get(origin, origin),
        "evidence": links,
        "influence": {
            "layer": item["layer"],
            "importance": item["importance"],
            "last_used_at": item.get("last_used_at"),
            "project_scope": "global learner memory" if item["project_id"] is None else f"project {item['project_id']}",
            "retrieval_weights": {"fts": 0.45, "vector": 0.40, "recency": 0.10, "importance": 0.05},
            "used_by": [
                "memory search before teaching replies",
                "capability context preparation",
                "mastery and planner context where relevant",
            ],
        },
    }


@router.patch("/profile")
def update_profile(conn: Db, payload: ProfileUpdate) -> dict:
    return {"profile": memory.update_profile(
        conn, display_name=payload.display_name, preferences=payload.preferences
    )}
