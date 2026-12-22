"""Immersive reading endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..deps import Db
from ..services import reading

router = APIRouter(prefix="/api", tags=["reading"])

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
    ".markdown": "text/plain; charset=utf-8",
    ".html": "text/plain; charset=utf-8",
    ".htm": "text/plain; charset=utf-8",
    ".csv": "text/plain; charset=utf-8",
    ".json": "application/json",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
}

# Only formats that cannot execute script in the browser's origin are inline.
INLINE_EXTENSIONS = {".pdf", ".mp3", ".wav", ".m4a", ".ogg", ".webm"}


class ProgressUpdate(BaseModel):
    chunk_id: int | None = None
    page: int | None = Field(None, ge=1)


class HighlightCreate(BaseModel):
    selected_text: str = Field(..., min_length=2, max_length=8000)
    chunk_id: int | None = None
    page: int | None = Field(None, ge=1)
    note: str = Field("", max_length=2000)


@router.get("/projects/{project_id}/reading/{document_id}")
def reading_state(conn: Db, project_id: int, document_id: int, page: int | None = None, limit: int = 60, offset: int = 0) -> dict:
    session = reading.get_session(conn, project_id, document_id)
    content = reading.chunks(conn, project_id, document_id, page=page, limit=limit, offset=offset)
    return {"session": session, **content}


@router.post("/projects/{project_id}/reading/{document_id}/progress")
def update_progress(conn: Db, project_id: int, document_id: int, payload: ProgressUpdate) -> dict:
    return {"session": reading.update_progress(conn, project_id, document_id, chunk_id=payload.chunk_id, page=payload.page)}


@router.post("/projects/{project_id}/reading/{document_id}/highlights", status_code=201)
def add_highlight(conn: Db, project_id: int, document_id: int, payload: HighlightCreate) -> dict:
    return {"highlight": reading.add_highlight(
        conn, project_id, document_id, selected_text=payload.selected_text,
        chunk_id=payload.chunk_id, page=payload.page, note=payload.note,
    )}


@router.delete("/reading-highlights/{highlight_id}")
def delete_highlight(conn: Db, highlight_id: int) -> dict:
    return {"deleted": reading.delete_highlight(conn, highlight_id)}


@router.get("/documents/{document_id}/file")
def document_file(conn: Db, document_id: int) -> FileResponse:
    path, ext, title = reading.stored_file(conn, document_id)
    media_type = MEDIA_TYPES.get(ext, "application/octet-stream")
    inline = ext in INLINE_EXTENSIONS
    return FileResponse(
        path,
        media_type=media_type,
        filename=f"{title}{ext}",
        content_disposition_type="inline" if inline else "attachment",
    )


@router.get("/documents/{document_id}/search")
def search_document(conn: Db, document_id: int, q: str, limit: int = 20) -> dict:
    row = conn.execute("SELECT project_id FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"results": reading.search(conn, row["project_id"], document_id, q, limit)}
