"""Flashcard and spaced-repetition endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, Response

from ..deps import Db
from ..services import flashcards, practice

router = APIRouter(prefix="/api", tags=["flashcards"])


class CardCreate(BaseModel):
    front: str = Field(..., min_length=1, max_length=4000)
    back: str = Field(..., min_length=1, max_length=8000)
    card_type: str = Field("basic", max_length=50)
    tags: list[str] = Field(default_factory=list, max_length=10)


class CardUpdate(BaseModel):
    front: str | None = Field(None, min_length=1, max_length=4000)
    back: str | None = Field(None, min_length=1, max_length=8000)
    tags: list[str] | None = None


class ReviewCreate(BaseModel):
    rating: int = Field(..., ge=1, le=4)


class GenerateCards(BaseModel):
    topic: str = Field(..., min_length=2, max_length=300)
    count: int = Field(3, ge=1, le=8)


@router.get("/projects/{project_id}/flashcards")
def list_cards(conn: Db, project_id: int) -> dict:
    return {"cards": flashcards.list_cards(conn, project_id), "counts": flashcards.queue_counts(conn, project_id)}


@router.post("/projects/{project_id}/flashcards", status_code=201)
def create_card(conn: Db, project_id: int, payload: CardCreate) -> dict:
    return {"card": flashcards.create_card(
        conn, project_id=project_id, front=payload.front, back=payload.back,
        card_type=payload.card_type, tags=payload.tags,
    )}


@router.get("/projects/{project_id}/review-queue")
def review_queue(conn: Db, project_id: int, limit: int = 50) -> dict:
    return {
        "queue": flashcards.due_queue(conn, project_id, limit=limit),
        "counts": flashcards.queue_counts(conn, project_id),
    }


@router.get("/projects/{project_id}/review-history")
def review_history(conn: Db, project_id: int) -> dict:
    return {"reviews": flashcards.review_history(conn, project_id)}


@router.patch("/flashcards/{card_id}")
def update_card(conn: Db, card_id: int, payload: CardUpdate) -> dict:
    return {"card": flashcards.update_card(conn, card_id, payload.front, payload.back, payload.tags)}


@router.delete("/flashcards/{card_id}")
def delete_card(conn: Db, card_id: int) -> dict:
    return {"deleted": flashcards.delete_card(conn, card_id)}


@router.post("/flashcards/{card_id}/review")
def review(conn: Db, card_id: int, payload: ReviewCreate) -> dict:
    return {"card": flashcards.review(conn, card_id, payload.rating)}


@router.post("/projects/{project_id}/flashcards/generate")
def generate_cards(conn: Db, project_id: int, payload: GenerateCards) -> dict:
    cards = practice.generate_flashcards(conn, project_id=project_id, topic=payload.topic, count=payload.count)
    return {"cards": cards}


@router.get("/projects/{project_id}/flashcards/export")
def export_cards(conn: Db, project_id: int, format: str = "tsv") -> Response:
    content, media_type = flashcards.export_cards(conn, project_id, fmt=format)
    extension = "json" if format == "json" else "tsv"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="learner-agent-cards-{project_id}.{extension}"'},
    )


@router.post("/mistakes/{mistake_id}/make-card", status_code=201)
def card_from_mistake(conn: Db, mistake_id: int) -> dict:
    return {"card": flashcards.create_from_mistake(conn, mistake_id)}
