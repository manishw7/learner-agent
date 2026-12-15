"""Project-scoped tools. The model can never address another project's data here."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..services import project
from .registry import ToolContext, ToolRegistry, ToolSpec


class NoArgs(BaseModel):
    pass


class UpdateProjectArgs(BaseModel):
    objective: str | None = Field(None, max_length=2000, description="Refined learning objective")
    description: str | None = Field(None, max_length=2000)
    target_level: str | None = Field(None, max_length=200)


def get_project_context(ctx: ToolContext, args: NoArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    return {"ok": True, "context": project.context_panel(ctx.conn, ctx.project_id)}


def list_projects(ctx: ToolContext, args: NoArgs) -> dict:
    projects = project.list_projects(ctx.conn)
    return {
        "ok": True,
        "projects": [
            {"id": item["id"], "name": item["name"], "objective": item["objective"], "status": item["status"]}
            for item in projects
        ],
    }


def update_project(ctx: ToolContext, args: UpdateProjectArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    fields = {key: value for key, value in args.model_dump().items() if value is not None}
    if not fields:
        return {"ok": False, "error": "Nothing to update"}
    updated = project.update_project(ctx.conn, ctx.project_id, fields)
    return {"ok": True, "project": {key: updated[key] for key in ("id", "name", "objective", "target_level")}}


def register(registry: ToolRegistry) -> None:
    registry.register(ToolSpec(
        name="get_project_context",
        description="Get the current project's objective, progress, mastery, reviews and weak concepts.",
        input_model=NoArgs,
        handler=get_project_context,
    ))
    registry.register(ToolSpec(
        name="list_projects",
        description="List the learner's learning projects (read-only overview).",
        input_model=NoArgs,
        handler=list_projects,
        model_exposed=False,
    ))
    registry.register(ToolSpec(
        name="update_project",
        description="Refine the current project's objective, description or target level after discussing it with the learner.",
        input_model=UpdateProjectArgs,
        handler=update_project,
        permission="write",
    ))
