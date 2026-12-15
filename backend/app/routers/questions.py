"""Question Bank endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter

from ..deps import Db
from ..services import question_bank

router = APIRouter(prefix="/api", tags=["questions"])


class QuestionCreate(BaseModel):
    question: str = Field(..., min_length=5, max_length=8000)
    question_type: str = "short_answer"
    difficulty: str = "medium"
    subject: str = Field("", max_length=100)
    topic: str = Field("", max_length=200)
    reference_answer: str = Field("", max_length=8000)
    explanation: str = Field("", max_length=8000)
    tags: list[str] = Field(default_factory=list, max_length=20)
    source_document_id: int | None = None


class QuestionUpdate(BaseModel):
    question: str | None = Field(None, min_length=5, max_length=8000)
    question_type: str | None = None
    difficulty: str | None = None
    subject: str | None = Field(None, max_length=100)
    topic: str | None = Field(None, max_length=200)
    reference_answer: str | None = Field(None, max_length=8000)
    explanation: str | None = Field(None, max_length=8000)
    tags: list[str] | None = None
    review_status: str | None = None


class AttemptCreate(BaseModel):
    answer: str = Field(..., min_length=1, max_length=20000)
    confidence: float | None = Field(None, ge=0, le=1)
    hint_level: int = Field(0, ge=0, le=4)


class GenerateRequest(BaseModel):
    topic: str = Field("", max_length=500)
    count: int = Field(5, ge=1, le=10)
    difficulty: str = "medium"


class LessonRequest(BaseModel):
    lesson_id: int
    count: int = Field(4, ge=1, le=8)


class DocumentRequest(BaseModel):
    document_id: int
    topic: str = Field("", max_length=500)
    count: int = Field(5, ge=1, le=8)


class MistakeRequest(BaseModel):
    mistake_id: int


class SessionRequest(BaseModel):
    session_id: int
    count: int = Field(4, ge=1, le=8)


class ToPractice(BaseModel):
    kind: str = "quiz"


@router.get("/projects/{project_id}/questions")
def list_questions(
    conn: Db,
    project_id: int,
    search: str = "",
    topic: str = "",
    subject: str = "",
    difficulty: str = "",
    question_type: str = "",
    review_status: str = "",
    source_kind: str = "",
    limit: int = 200,
    offset: int = 0,
) -> dict:
    return {
        "questions": question_bank.list_questions(
            conn, project_id, search=search, topic=topic, subject=subject, difficulty=difficulty,
            question_type=question_type, review_status=review_status, source_kind=source_kind,
            limit=limit, offset=offset,
        ),
        "stats": question_bank.stats(conn, project_id),
    }


@router.post("/projects/{project_id}/questions", status_code=201)
def create_question(conn: Db, project_id: int, payload: QuestionCreate) -> dict:
    question, duplicate = question_bank.create_question(
        conn, project_id=project_id, **payload.model_dump()
    )
    return {"question": question, "duplicate": duplicate}


@router.get("/questions/{question_id}")
def get_question(conn: Db, question_id: int) -> dict:
    return {"question": question_bank.get_question(conn, question_id)}


@router.patch("/questions/{question_id}")
def update_question(conn: Db, question_id: int, payload: QuestionUpdate) -> dict:
    return {"question": question_bank.update_question(conn, question_id, payload.model_dump(exclude_unset=True))}


@router.delete("/questions/{question_id}")
def delete_question(conn: Db, question_id: int) -> dict:
    return {"deleted": question_bank.delete_question(conn, question_id)}


@router.post("/questions/{question_id}/attempts", status_code=201)
def attempt(conn: Db, question_id: int, payload: AttemptCreate) -> dict:
    return question_bank.record_attempt(
        conn, question_id, answer=payload.answer, confidence=payload.confidence, hint_level=payload.hint_level
    )


@router.post("/questions/{question_id}/to-practice", status_code=201)
def to_practice(conn: Db, question_id: int, payload: ToPractice) -> dict:
    return {"exercise": question_bank.to_exercise(conn, question_id, payload.kind)}


@router.post("/questions/{question_id}/to-flashcard", status_code=201)
def to_flashcard(conn: Db, question_id: int) -> dict:
    return {"card": question_bank.to_flashcard(conn, question_id)}


@router.post("/projects/{project_id}/questions/generate", status_code=201)
def generate(conn: Db, project_id: int, payload: GenerateRequest) -> dict:
    return {"questions": question_bank.generate_from_topic(
        conn, project_id, payload.topic, payload.count, payload.difficulty
    )}


@router.post("/projects/{project_id}/questions/from-lesson", status_code=201)
def from_lesson(conn: Db, project_id: int, payload: LessonRequest) -> dict:
    return {"questions": question_bank.generate_from_lesson(conn, project_id, payload.lesson_id, payload.count)}


@router.post("/projects/{project_id}/questions/from-document", status_code=201)
def from_document(conn: Db, project_id: int, payload: DocumentRequest) -> dict:
    return {"questions": question_bank.generate_from_document(
        conn, project_id, payload.document_id, payload.topic, payload.count
    )}


@router.post("/projects/{project_id}/questions/from-mistake", status_code=201)
def from_mistake(conn: Db, project_id: int, payload: MistakeRequest) -> dict:
    return {"question": question_bank.from_mistake(conn, project_id, payload.mistake_id)}


@router.post("/projects/{project_id}/questions/from-session", status_code=201)
def from_session(conn: Db, project_id: int, payload: SessionRequest) -> dict:
    return {"questions": question_bank.generate_from_session(
        conn, project_id, payload.session_id, payload.count
    )}
