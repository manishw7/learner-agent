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


@router.patch("/profile")
def update_profile(conn: Db, payload: ProfileUpdate) -> dict:
    return {"profile": memory.update_profile(
        conn, display_name=payload.display_name, preferences=payload.preferences
    )}
