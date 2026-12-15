"""Diagnostic assessment endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter

from ..deps import Db
from ..services import diagnostic

router = APIRouter(prefix="/api", tags=["diagnostic"])


class StartRequest(BaseModel):
    question_count: int = Field(5, ge=3, le=8)


class AnswerRequest(BaseModel):
    answer: str = Field("", max_length=8000)
    confidence: float | None = Field(None, ge=0, le=1)


class HintRequest(BaseModel):
    level: int = Field(1, ge=1, le=4)


@router.get("/projects/{project_id}/diagnostics")
def list_runs(conn: Db, project_id: int) -> dict:
    return {"runs": diagnostic.list_runs(conn, project_id)}


@router.post("/projects/{project_id}/diagnostics", status_code=201)
def start(conn: Db, project_id: int, payload: StartRequest) -> dict:
    return {"run": diagnostic.start_run(conn, project_id, payload.question_count)}


@router.get("/diagnostics/{run_id}")
def get_run(conn: Db, run_id: int) -> dict:
    return {"run": diagnostic.get_run(conn, run_id)}


@router.post("/diagnostics/{run_id}/finish")
def finish(conn: Db, run_id: int) -> dict:
    return {"run": diagnostic.finish_run(conn, run_id)}


@router.post("/diagnostic-items/{item_id}/answer")
def answer(conn: Db, item_id: int, payload: AnswerRequest) -> dict:
    return {"item": diagnostic.answer_item(conn, item_id, answer=payload.answer, confidence=payload.confidence)}


@router.post("/diagnostic-items/{item_id}/hint")
def hint(conn: Db, item_id: int, payload: HintRequest) -> dict:
    return diagnostic.get_hint(conn, item_id, payload.level)
