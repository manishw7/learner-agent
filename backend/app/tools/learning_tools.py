"""Learning-flow tools: what to do next and what a lesson contains."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..services import planner
from .registry import ToolContext, ToolRegistry, ToolSpec


class NoArgs(BaseModel):
    pass


class LessonArgs(BaseModel):
    lesson_id: int = Field(..., ge=1)


def next_task(ctx: ToolContext, args: NoArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    signals = planner.project_signals(ctx.conn, ctx.project_id)
    return {
        "ok": True,
        "next_lesson": signals["next_lesson"],
        "due_reviews": signals["queues"]["due"],
        "overdue_reviews": signals["queues"]["overdue"],
        "open_mistake": signals["open_mistake"],
        "modules": signals["modules"],
        "has_diagnostic": signals["diagnostic"] is not None,
        "mastery": signals["stats"]["mastery"],
    }


def lesson_content(ctx: ToolContext, args: LessonArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    row = ctx.conn.execute(
        "SELECT id, title, summary, content, status, kind, objectives FROM lessons WHERE id = ? AND project_id = ?",
        (args.lesson_id, ctx.project_id),
    ).fetchone()
    if not row:
        return {"ok": False, "error": "Lesson not found in this project"}
    data = dict(row)
    data["content"] = (data["content"] or "")[:5000]
    return {"ok": True, "lesson": data}


def register(registry: ToolRegistry) -> None:
    registry.register(ToolSpec(
        name="get_next_learning_task",
        description="See the next unfinished lesson, due reviews and open mistake for this project.",
        input_model=NoArgs,
        handler=next_task,
    ))
    registry.register(ToolSpec(
        name="get_lesson_content",
        description="Read a lesson's stored material for this project.",
        input_model=LessonArgs,
        handler=lesson_content,
    ))
