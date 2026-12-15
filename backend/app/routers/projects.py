"""Learning project management."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from ..deps import Db
from ..services import project

router = APIRouter(prefix="/api", tags=["projects"])


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=4000)
    objective: str = Field("", max_length=4000)
    start_level: str = Field("", max_length=200)
    target_level: str = Field("", max_length=200)
    deadline: str | None = None
    weekly_minutes: int = Field(300, ge=0, le=10080)


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)
    objective: str | None = Field(None, max_length=4000)
    start_level: str | None = Field(None, max_length=200)
    target_level: str | None = Field(None, max_length=200)
    deadline: str | None = None
    weekly_minutes: int | None = Field(None, ge=0, le=10080)
    status: str | None = None


class FeasibilityRequest(BaseModel):
    start_level: str = ""
    target_level: str = ""
    deadline: str | None = None
    weekly_minutes: int = Field(300, ge=0, le=10080)


class LinkRequest(BaseModel):
    linked_project_id: int
    note: str = Field("", max_length=500)


@router.get("/projects")
def list_projects(conn: Db, include_archived: bool = False) -> dict:
    return {"projects": project.list_projects(conn, include_archived=include_archived)}


@router.post("/projects", status_code=201)
def create_project(conn: Db, payload: ProjectCreate) -> dict:
    created = project.create_project(conn, **payload.model_dump())
    check = project.feasibility(
        start_level=created["start_level"],
        target_level=created["target_level"],
        deadline=created["deadline"],
        weekly_minutes=created["weekly_minutes"],
    )
    return {"project": created, "feasibility": check}


@router.post("/projects/feasibility")
def check_feasibility(payload: FeasibilityRequest) -> dict:
    return project.feasibility(**payload.model_dump())


@router.get("/projects/{project_id}")
def get_project(conn: Db, project_id: int) -> dict:
    return project.serialize_project(conn, project_id)


@router.patch("/projects/{project_id}")
def update_project(conn: Db, project_id: int, payload: ProjectUpdate) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    return project.update_project(conn, project_id, fields)


@router.post("/projects/{project_id}/archive")
def archive_project(conn: Db, project_id: int) -> dict:
    return project.update_project(conn, project_id, {"status": "archived"})


@router.post("/projects/{project_id}/restore")
def restore_project(conn: Db, project_id: int) -> dict:
    return project.update_project(conn, project_id, {"status": "active"})


@router.delete("/projects/{project_id}")
def delete_project(conn: Db, project_id: int, confirm: bool = False) -> dict:
    project.get_project(conn, project_id)
    if not confirm:
        raise HTTPException(status_code=400, detail="Deleting a project erases its learning history. Pass confirm=true after making a backup.")
    conn.execute("DELETE FROM embeddings WHERE project_id = ?", (project_id,))
    conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    conn.commit()
    return {"deleted": True, "project_id": project_id}


@router.get("/projects/{project_id}/context")
def context(conn: Db, project_id: int) -> dict:
    return project.context_panel(conn, project_id)


@router.get("/projects/{project_id}/links")
def links(conn: Db, project_id: int) -> dict:
    return {"links": project.list_links(conn, project_id)}


@router.post("/projects/{project_id}/links")
def add_link(conn: Db, project_id: int, payload: LinkRequest) -> dict:
    project.link_projects(conn, project_id, payload.linked_project_id, payload.note)
    return {"links": project.list_links(conn, project_id)}


@router.delete("/projects/{project_id}/links/{linked_project_id}")
def remove_link(conn: Db, project_id: int, linked_project_id: int) -> dict:
    project.unlink_projects(conn, project_id, linked_project_id)
    return {"links": project.list_links(conn, project_id)}
