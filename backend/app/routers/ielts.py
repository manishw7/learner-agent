"""IELTS Academic project and practice endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter

from ..deps import Db
from ..services import ielts

router = APIRouter(prefix="/api", tags=["ielts"])


class IeltsCreate(BaseModel):
    name: str = Field("IELTS Academic", min_length=1, max_length=200)
    target_overall: float = Field(7.0, ge=0, le=9)
    target_bands: dict[str, float] = Field(default_factory=dict)
    test_date: str | None = None
    weekly_hours: float = Field(6, ge=0, le=60)
    current_ability: str = Field("", max_length=1000)
    previous_results: list[dict] = Field(default_factory=list)
    intensity: str = "balanced"


class BaselineRequest(BaseModel):
    diagnostic_run_id: int


class WritingRequest(BaseModel):
    task_type: int = Field(..., ge=1, le=2)
    prompt: str = Field(..., min_length=10, max_length=6000)
    essay: str = Field(..., min_length=40, max_length=30000)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class SpeakingRequest(BaseModel):
    part: int = Field(1, ge=1, le=3)
    prompt: str = Field(..., min_length=5, max_length=3000)
    transcript: str = Field(..., min_length=15, max_length=30000)
    audio_document_id: int | None = None
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class ReadingRequest(BaseModel):
    difficulty: str = "medium"
    topic: str = Field("", max_length=300)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class ListeningRequest(BaseModel):
    transcript: str = Field(..., min_length=40, max_length=20000)
    question_count: int = Field(5, ge=1, le=10)
    audio_document_id: int | None = None
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class RevisionsRequest(BaseModel):
    count: int = Field(8, ge=1, le=12)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class MockRequest(BaseModel):
    minutes: int = Field(170, ge=10, le=300)


class MockSubmit(BaseModel):
    reading_answers: list[dict] = Field(default_factory=list, max_length=30)


@router.get("/ielts/blueprint")
def blueprint() -> dict:
    return {"skills": ielts.SKILLS, "blueprint": ielts.BLUEPRINT}


@router.post("/ielts/projects", status_code=201)
def create_project(conn: Db, payload: IeltsCreate) -> dict:
    return ielts.create_ielts_project(
        conn, name=payload.name, target_overall=payload.target_overall,
        target_bands=payload.target_bands, test_date=payload.test_date,
        weekly_hours=payload.weekly_hours, current_ability=payload.current_ability,
        previous_results=payload.previous_results, intensity=payload.intensity,
    )


@router.get("/projects/{project_id}/ielts")
def get_ielts(conn: Db, project_id: int) -> dict:
    return ielts.get_ielts(conn, project_id)


@router.post("/projects/{project_id}/ielts/baseline")
def baseline(conn: Db, project_id: int, payload: BaselineRequest) -> dict:
    return {"baseline": ielts.record_baseline(conn, project_id, payload.diagnostic_run_id)}


@router.post("/projects/{project_id}/ielts/writing", status_code=201)
def writing(conn: Db, project_id: int, payload: WritingRequest) -> dict:
    return ielts.evaluate_writing(
        conn, project_id, task_type=payload.task_type, prompt=payload.prompt,
        essay=payload.essay, reasoning=payload.reasoning_mode,
    )


@router.post("/projects/{project_id}/ielts/speaking", status_code=201)
def speaking(conn: Db, project_id: int, payload: SpeakingRequest) -> dict:
    return ielts.evaluate_speaking(
        conn, project_id, part=payload.part, prompt=payload.prompt, transcript=payload.transcript,
        audio_document_id=payload.audio_document_id, reasoning=payload.reasoning_mode,
    )


@router.post("/projects/{project_id}/ielts/reading", status_code=201)
def reading(conn: Db, project_id: int, payload: ReadingRequest) -> dict:
    return ielts.generate_reading(
        conn, project_id, difficulty=payload.difficulty, topic=payload.topic, reasoning=payload.reasoning_mode,
    )


@router.post("/projects/{project_id}/ielts/listening", status_code=201)
def listening(conn: Db, project_id: int, payload: ListeningRequest) -> dict:
    return ielts.generate_listening(
        conn, project_id, transcript=payload.transcript, question_count=payload.question_count,
        audio_document_id=payload.audio_document_id, reasoning=payload.reasoning_mode,
    )


@router.post("/projects/{project_id}/ielts/revisions", status_code=201)
def revisions(conn: Db, project_id: int, payload: RevisionsRequest) -> dict:
    return {"cards": ielts.generate_revisions(conn, project_id, payload.count, payload.reasoning_mode)}


@router.get("/projects/{project_id}/ielts/plan")
def plan(conn: Db, project_id: int) -> dict:
    return ielts.weekly_plan(conn, project_id)


@router.post("/projects/{project_id}/ielts/mock", status_code=201)
def mock(conn: Db, project_id: int, payload: MockRequest) -> dict:
    return ielts.start_mock(conn, project_id, payload.minutes)


@router.post("/ielts/mock/{attempt_id}/submit")
def mock_submit(conn: Db, attempt_id: int, payload: MockSubmit) -> dict:
    return ielts.submit_mock(conn, attempt_id, payload.model_dump())
