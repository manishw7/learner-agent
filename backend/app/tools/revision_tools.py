"""Revision tools. Python computes every review date; the model never does."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from pydantic import BaseModel, Field

from ..services import flashcards
from .registry import ToolContext, ToolRegistry, ToolSpec


class NoArgs(BaseModel):
    pass


class ReassessmentArgs(BaseModel):
    concept: str = Field(..., min_length=2, max_length=300)
    question: str = Field(..., min_length=5, max_length=1000)
    answer: str = Field(..., min_length=1, max_length=3000)


def due_reviews(ctx: ToolContext, args: NoArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    counts = flashcards.queue_counts(ctx.conn, ctx.project_id)
    cards = flashcards.due_queue(ctx.conn, ctx.project_id, limit=10)
    return {
        "ok": True,
        "counts": counts,
        "due_cards": [{"id": card["id"], "front": card["front"], "due": card["due"], "state": card["state"]} for card in cards],
        "note": "Answers are intentionally not returned here. The learner reviews them in the Review Centre.",
    }


def schedule_reassessment(ctx: ToolContext, args: ReassessmentArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    card = flashcards.create_card(
        ctx.conn,
        project_id=ctx.project_id,
        front=args.question,
        back=args.answer,
        card_type="reassessment",
        source="teacher",
        tags=[args.concept],
    )
    # Deterministic policy: reassessment cards become due one day from now.
    due = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(timespec="seconds")
    ctx.conn.execute("UPDATE flashcards SET due = ? WHERE id = ?", (due, card["id"]))
    ctx.conn.commit()
    return {"ok": True, "card_id": card["id"], "due": due, "policy": "one day after creation"}


def register(registry: ToolRegistry) -> None:
    registry.register(ToolSpec(
        name="get_due_reviews",
        description="List due review counts and card fronts for this project.",
        input_model=NoArgs,
        handler=due_reviews,
    ))
    registry.register(ToolSpec(
        name="schedule_reassessment",
        description="Add a reassessment card for a concept; Python sets the due date.",
        input_model=ReassessmentArgs,
        handler=schedule_reassessment,
        permission="write",
    ))
