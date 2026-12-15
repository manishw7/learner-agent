"""Teaching room endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter

from ..deps import Db
from ..services import teaching

router = APIRouter(prefix="/api", tags=["teaching"])


class SessionCreate(BaseModel):
    mode: str = "socratic"
    title: str | None = Field(None, max_length=200)
    lesson_id: int | None = None


class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=20000)
    hint_level: int = Field(0, ge=0, le=4)


@router.get("/projects/{project_id}/sessions")
def list_sessions(conn: Db, project_id: int) -> dict:
    return {"sessions": teaching.list_sessions(conn, project_id)}


@router.post("/projects/{project_id}/sessions", status_code=201)
def create_session(conn: Db, project_id: int, payload: SessionCreate) -> dict:
    return {"session": teaching.create_session(
        conn, project_id, mode=payload.mode, title=payload.title, lesson_id=payload.lesson_id
    )}


@router.get("/sessions/{session_id}")
def get_session(conn: Db, session_id: int) -> dict:
    return {"session": teaching.get_session(conn, session_id)}


@router.delete("/sessions/{session_id}")
def delete_session(conn: Db, session_id: int) -> dict:
    return {"deleted": teaching.delete_session(conn, session_id)}


@router.post("/sessions/{session_id}/messages")
def send_message(conn: Db, session_id: int, payload: MessageCreate) -> dict:
    return teaching.send_message(conn, session_id, payload.content, hint_level=payload.hint_level)


@router.post("/sessions/{session_id}/end")
def end_session(conn: Db, session_id: int) -> dict:
    return {"session": teaching.end_session(conn, session_id)}
