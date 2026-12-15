"""Mistake journal endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, Response

from ..deps import Db
from ..services import mistakes

router = APIRouter(prefix="/api", tags=["mistakes"])


class MistakeUpdate(BaseModel):
    correct_explanation: str | None = Field(None, max_length=4000)
    retest_question: str | None = Field(None, max_length=2000)
    error_category: str | None = Field(None, max_length=80)
    related_concepts: list[str] | None = None
    resolution_note: str | None = Field(None, max_length=2000)
    resolved: bool | None = None
    review_date: str | None = None


@router.get("/projects/{project_id}/mistakes")
def list_mistakes(
    conn: Db,
    project_id: int,
    resolved: bool | None = None,
    category: str | None = None,
) -> dict:
    return {"mistakes": mistakes.list_mistakes(conn, project_id, resolved=resolved, category=category)}


@router.get("/projects/{project_id}/mistake-patterns")
def patterns(conn: Db, project_id: int) -> dict:
    return {"patterns": mistakes.patterns(conn, project_id)}


@router.get("/mistakes/{mistake_id}")
def get_mistake(conn: Db, mistake_id: int) -> dict:
    item = mistakes.get_mistake(conn, mistake_id)
    if not item:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Mistake not found")
    return {"mistake": item}


@router.patch("/mistakes/{mistake_id}")
def update_mistake(conn: Db, mistake_id: int, payload: MistakeUpdate) -> dict:
    return {"mistake": mistakes.update_mistake(conn, mistake_id, payload.model_dump(exclude_unset=True))}


@router.delete("/mistakes/{mistake_id}")
def delete_mistake(conn: Db, mistake_id: int) -> dict:
    return {"deleted": mistakes.delete_mistake(conn, mistake_id)}


@router.get("/projects/{project_id}/mistakes/export")
def export_mistakes(conn: Db, project_id: int, format: str = "csv") -> Response:
    if format == "json":
        content, media_type, extension = mistakes.export_json(conn, project_id), "application/json", "json"
    else:
        content, media_type, extension = mistakes.export_csv(conn, project_id), "text/csv", "csv"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="learner-agent-mistakes-{project_id}.{extension}"'},
    )
