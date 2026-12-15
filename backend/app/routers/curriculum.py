"""Curriculum, module and lesson endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from ..deps import Db
from ..services import curriculum

router = APIRouter(prefix="/api", tags=["curriculum"])


class GenerateRequest(BaseModel):
    diagnostic_run_id: int | None = None
    extra_instructions: str = Field("", max_length=2000)


class ModuleUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)
    status: str | None = None
    order_index: int | None = Field(None, ge=0)
    mastery: float | None = Field(None, ge=0, le=1)
    mastery_source: str | None = Field(None, max_length=100)


class LessonUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    summary: str | None = Field(None, max_length=2000)
    content: str | None = Field(None, max_length=200_000)
    status: str | None = None
    order_index: int | None = Field(None, ge=0)


class LessonCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    summary: str = Field("", max_length=2000)
    kind: str = "lesson"


@router.get("/projects/{project_id}/curriculum")
def get_curriculum(conn: Db, project_id: int, include_inactive: bool = False) -> dict:
    result = curriculum.get_curriculum(conn, project_id, include_inactive=include_inactive)
    return {"curriculum": result}


@router.post("/projects/{project_id}/curriculum/generate")
def generate(conn: Db, project_id: int, payload: GenerateRequest) -> dict:
    return {"curriculum": curriculum.generate_curriculum(
        conn, project_id,
        diagnostic_run_id=payload.diagnostic_run_id,
        extra_instructions=payload.extra_instructions,
    )}


@router.patch("/modules/{module_id}")
def update_module(conn: Db, module_id: int, payload: ModuleUpdate) -> dict:
    return {"module": curriculum.update_module(conn, module_id, payload.model_dump(exclude_unset=True))}


@router.delete("/modules/{module_id}")
def delete_module(conn: Db, module_id: int, confirm: bool = False) -> dict:
    row = conn.execute("SELECT id FROM modules WHERE id = ?", (module_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Module not found")
    if not confirm:
        raise HTTPException(status_code=400, detail="This deletes the module and its lessons. Pass confirm=true.")
    conn.execute("DELETE FROM modules WHERE id = ?", (module_id,))
    conn.commit()
    return {"deleted": True, "module_id": module_id}


@router.post("/modules/{module_id}/lessons", status_code=201)
def create_lesson(conn: Db, module_id: int, payload: LessonCreate) -> dict:
    return {"lesson": curriculum.create_lesson_manual(conn, module_id, payload.title, payload.summary, payload.kind)}


@router.get("/lessons/{lesson_id}")
def get_lesson(conn: Db, lesson_id: int) -> dict:
    row = conn.execute(
        "SELECT l.*, m.title AS module_title FROM lessons l JOIN modules m ON m.id = l.module_id WHERE l.id = ?",
        (lesson_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return {"lesson": dict(row)}


@router.patch("/lessons/{lesson_id}")
def update_lesson(conn: Db, lesson_id: int, payload: LessonUpdate) -> dict:
    return {"lesson": curriculum.update_lesson(conn, lesson_id, payload.model_dump(exclude_unset=True))}


@router.delete("/lessons/{lesson_id}")
def delete_lesson(conn: Db, lesson_id: int, confirm: bool = False) -> dict:
    row = conn.execute("SELECT id FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Lesson not found")
    if not confirm:
        raise HTTPException(status_code=400, detail="Pass confirm=true to delete this lesson.")
    conn.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
    conn.commit()
    return {"deleted": True, "lesson_id": lesson_id}


@router.post("/lessons/{lesson_id}/generate")
def generate_lesson(conn: Db, lesson_id: int) -> dict:
    return curriculum.generate_lesson(conn, lesson_id)
