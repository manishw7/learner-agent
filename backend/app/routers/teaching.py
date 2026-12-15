"""Teaching room endpoints."""
from __future__ import annotations

import asyncio
import json
import threading

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from .. import db
from ..deps import Db
from ..services import teaching

router = APIRouter(prefix="/api", tags=["teaching"])


class SessionCreate(BaseModel):
    mode: str = "socratic"
    title: str | None = Field(None, max_length=200)
    lesson_id: int | None = None
    skill_id: int | None = None


class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=20000)
    hint_level: int = Field(0, ge=0, le=4)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


@router.get("/projects/{project_id}/sessions")
def list_sessions(conn: Db, project_id: int) -> dict:
    return {"sessions": teaching.list_sessions(conn, project_id)}


@router.post("/projects/{project_id}/sessions", status_code=201)
def create_session(conn: Db, project_id: int, payload: SessionCreate) -> dict:
    context = {"skill_id": payload.skill_id} if payload.skill_id else None
    return {"session": teaching.create_session(
        conn, project_id, mode=payload.mode, title=payload.title, lesson_id=payload.lesson_id,
        context=context,
    )}


@router.get("/sessions/{session_id}")
def get_session(conn: Db, session_id: int) -> dict:
    return {"session": teaching.get_session(conn, session_id)}


@router.delete("/sessions/{session_id}")
def delete_session(conn: Db, session_id: int) -> dict:
    return {"deleted": teaching.delete_session(conn, session_id)}


@router.post("/sessions/{session_id}/messages")
def send_message(conn: Db, session_id: int, payload: MessageCreate) -> dict:
    return teaching.send_message(
        conn, session_id, payload.content,
        hint_level=payload.hint_level, reasoning_mode=payload.reasoning_mode,
    )


@router.post("/sessions/{session_id}/messages/stream")
def stream_message(conn: Db, session_id: int, payload: MessageCreate, request: Request) -> StreamingResponse:
    session = conn.execute("SELECT ended_at FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session["ended_at"]:
        raise HTTPException(status_code=400, detail="This session has ended. Start a new one.")

    async def event_source():
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue(maxsize=1000)
        stop = threading.Event()

        def emit(event: dict | None) -> None:
            def put() -> None:
                try:
                    queue.put_nowait(event)
                except asyncio.QueueFull:
                    pass  # An abandoned client must not block generation or persistence.
            loop.call_soon_threadsafe(put)

        def worker() -> None:
            worker_conn = db.connect()
            generator = teaching.stream_message(
                worker_conn, session_id, payload.content,
                hint_level=payload.hint_level, reasoning_mode=payload.reasoning_mode,
            )
            try:
                for event in generator:
                    emit(event)
                    if stop.is_set():
                        break
            except Exception as exc:  # noqa: BLE001 - sent to the browser
                emit({"type": "error", "message": str(exc)})
            finally:
                try:
                    generator.close()  # persists the partial answer when stopped
                except Exception:  # noqa: BLE001
                    pass
                emit(None)
                worker_conn.close()

        threading.Thread(target=worker, name=f"teach-stream-{session_id}", daemon=True).start()
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=0.5)
                except asyncio.TimeoutError:
                    if await request.is_disconnected():
                        return
                    continue
                if event is None:
                    return
                yield f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
        finally:
            stop.set()

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.post("/sessions/{session_id}/end")
def end_session(conn: Db, session_id: int) -> dict:
    return {"session": teaching.end_session(conn, session_id)}
