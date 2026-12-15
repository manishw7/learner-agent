"""Skills and personas endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, Response

from ..deps import Db
from ..services import skills

router = APIRouter(prefix="/api", tags=["skills"])


class SkillCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str = Field("", max_length=500)
    content: str = Field("", max_length=20_000)
    persona: bool = False


class SkillUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = Field(None, max_length=500)
    content: str | None = Field(None, max_length=20_000)
    persona: bool | None = None
    approved: bool | None = None
    enabled: bool | None = None


class SkillImport(BaseModel):
    markdown: str = Field(..., min_length=3, max_length=20_000)


@router.get("/skills")
def list_skills(conn: Db, approved_only: bool = False) -> dict:
    return {"skills": skills.list_skills(conn, include_unapproved=not approved_only)}


@router.get("/skills/{skill_id}")
def get_skill(conn: Db, skill_id: int) -> dict:
    return {"skill": skills.get_skill(conn, skill_id)}


@router.post("/skills", status_code=201)
def create_skill(conn: Db, payload: SkillCreate) -> dict:
    return {"skill": skills.create_skill(
        conn, name=payload.name, description=payload.description, content=payload.content,
        persona=payload.persona, approved=True,
    )}


@router.patch("/skills/{skill_id}")
def update_skill(conn: Db, skill_id: int, payload: SkillUpdate) -> dict:
    return {"skill": skills.update_skill(conn, skill_id, payload.model_dump(exclude_unset=True))}


@router.post("/skills/{skill_id}/approve")
def approve_skill(conn: Db, skill_id: int) -> dict:
    return {"skill": skills.approve_skill(conn, skill_id)}


@router.delete("/skills/{skill_id}")
def delete_skill(conn: Db, skill_id: int) -> dict:
    return {"deleted": skills.delete_skill(conn, skill_id)}


@router.post("/skills/import", status_code=201)
def import_skill(conn: Db, payload: SkillImport) -> dict:
    return {"skill": skills.import_markdown(conn, payload.markdown), "approved": False}


@router.get("/skills/{skill_id}/export")
def export_skill(conn: Db, skill_id: int) -> Response:
    skill = skills.get_skill(conn, skill_id)
    markdown = skills.to_markdown(skill)
    return Response(
        content=markdown,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="skill-{skill_id}.md"'},
    )
