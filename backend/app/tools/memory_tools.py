"""Memory tools: retrieval, durable memories, mistakes and learner profile."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..services import memory, mistakes, retrieval
from .registry import ToolContext, ToolRegistry, ToolSpec


class SearchMemoryArgs(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    layer: Literal["learner", "project", "episodic", "semantic", "mistake", "procedural"] | None = None
    include_linked_projects: bool = Field(False, description="Only if the learner explicitly linked these projects")


class SaveMemoryArgs(BaseModel):
    content: str = Field(..., min_length=5, max_length=4000, description="Durable fact worth remembering later")
    layer: Literal["semantic", "episodic", "procedural"] = "semantic"
    importance: float = Field(0.6, ge=0, le=1)


class SaveMistakeArgs(BaseModel):
    task: str = Field(..., min_length=3, max_length=2000, description="The original task or question")
    learner_answer: str = Field("", max_length=3000)
    correct_explanation: str = Field("", max_length=3000)
    hint_level: int = Field(0, ge=0, le=4)
    error_category: Literal["conceptual", "procedural", "factual", "careless", "prerequisite_gap"] = "conceptual"
    related_concepts: list[str] = Field(default_factory=list, max_length=10)
    retest_question: str = Field("", max_length=1000)
    confidence: float | None = Field(None, ge=0, le=1)


class UpdateProfileArgs(BaseModel):
    display_name: str | None = Field(None, max_length=100)
    preference_key: str | None = Field(None, max_length=100)
    preference_value: str | None = Field(None, max_length=500)


class RelatedNotesArgs(BaseModel):
    concept: str = Field(..., min_length=2, max_length=300)


def search_memory(ctx: ToolContext, args: SearchMemoryArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    results = memory.search(
        ctx.conn,
        project_id=ctx.project_id,
        query=args.query,
        limit=6,
        layers=[args.layer] if args.layer else None,
        include_links=args.include_linked_projects,
    )
    return {
        "ok": True,
        "memories": [
            {"layer": item["layer"], "content": item["content"], "score": item["score"], "match": item["match"]}
            for item in results
        ],
    }


def save_memory(ctx: ToolContext, args: SaveMemoryArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    memory_id = memory.add_memory(
        ctx.conn, project_id=ctx.project_id, layer=args.layer, content=args.content,
        importance=args.importance, source="teacher",
    )
    return {"ok": True, "memory_id": memory_id, "saved": True}


def save_mistake(ctx: ToolContext, args: SaveMistakeArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    mistake_id = mistakes.record_mistake(
        ctx.conn,
        project_id=ctx.project_id,
        task=args.task,
        learner_answer=args.learner_answer,
        confidence=args.confidence,
        correct_explanation=args.correct_explanation,
        hint_level=args.hint_level,
        error_category=args.error_category,
        related_concepts=args.related_concepts,
        retest_question=args.retest_question,
        source="teaching",
    )
    return {"ok": True, "mistake_id": mistake_id, "saved": True}


def update_profile(ctx: ToolContext, args: UpdateProfileArgs) -> dict:
    current = memory.profile(ctx.conn)
    preferences = dict(current.get("preferences") or {})
    if args.preference_key and args.preference_value is not None:
        preferences[args.preference_key] = args.preference_value
    updated = memory.update_profile(
        ctx.conn,
        display_name=args.display_name,
        preferences=preferences if args.preference_key else None,
    )
    return {"ok": True, "profile": {"display_name": updated["display_name"], "preferences": updated["preferences"]}}


def related_notes(ctx: ToolContext, args: RelatedNotesArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    notes = retrieval.search_notes(ctx.conn, ctx.project_id, args.concept, limit=5)
    memories = memory.search(ctx.conn, project_id=ctx.project_id, query=args.concept, limit=5)
    return {
        "ok": True,
        "notes": notes,
        "memories": [{"layer": item["layer"], "content": item["content"]} for item in memories],
    }


def register(registry: ToolRegistry) -> None:
    registry.register(ToolSpec(
        name="search_memory",
        description="Search durable memories (mistakes, past sessions, concepts) for this project.",
        input_model=SearchMemoryArgs,
        handler=search_memory,
    ))
    registry.register(ToolSpec(
        name="save_memory",
        description="Save a durable fact, insight or strategy to memory for future sessions.",
        input_model=SaveMemoryArgs,
        handler=save_memory,
        permission="write",
    ))
    registry.register(ToolSpec(
        name="save_mistake",
        description="Record a learner mistake with its correction so it can be retested later.",
        input_model=SaveMistakeArgs,
        handler=save_mistake,
        permission="write",
    ))
    registry.register(ToolSpec(
        name="update_learner_profile",
        description="Update the learner's display name or a stable preference.",
        input_model=UpdateProfileArgs,
        handler=update_profile,
        permission="write",
    ))
    registry.register(ToolSpec(
        name="get_related_notes",
        description="Find notes and memories related to a concept.",
        input_model=RelatedNotesArgs,
        handler=related_notes,
    ))
