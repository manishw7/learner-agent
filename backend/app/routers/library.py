"""Knowledge library: uploads, processing, search and notes."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile

from .. import db
from ..deps import Db
from ..services import library, project, retrieval

router = APIRouter(prefix="/api", tags=["library"])


class NoteCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1, max_length=50_000)
    kind: str = Field("note", max_length=50)


def _process_document(document_id: int) -> None:
    conn = db.connect()
    try:
        library.process_document(conn, document_id)
    finally:
        conn.close()


@router.get("/projects/{project_id}/documents")
def list_documents(conn: Db, project_id: int) -> dict:
    project.get_project(conn, project_id)
    return {"documents": library.list_documents(conn, project_id)}


@router.post("/projects/{project_id}/documents", status_code=201)
async def upload_document(
    conn: Db,
    project_id: int,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(None),
) -> dict:
    project.get_project(conn, project_id)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    document_id, duplicate = library.create_document(
        conn, project_id=project_id, filename=file.filename or "upload", content=content, title=title
    )
    if not duplicate:
        background.add_task(_process_document, document_id)
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    data = dict(row)
    data.pop("stored_path", None)
    return {"document": data, "processing": not duplicate, "duplicate": duplicate}


@router.post("/documents/{document_id}/reindex")
def reindex_document(conn: Db, document_id: int) -> dict:
    return {"document": library.reindex_document(conn, document_id)}


@router.get("/documents/{document_id}")
def get_document(conn: Db, document_id: int) -> dict:
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    data = dict(row)
    data.pop("stored_path", None)
    counts = conn.execute(
        "SELECT COUNT(*) AS chunks FROM chunks WHERE document_id = ?", (document_id,)
    ).fetchone()
    data["chunks"] = counts["chunks"]
    return {"document": data}


@router.get("/documents/{document_id}/chunks")
def get_chunks(conn: Db, document_id: int, page: int | None = None, limit: int = 30, offset: int = 0) -> dict:
    row = conn.execute("SELECT id, title FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    clauses = ["document_id = ?"]
    params: list = [document_id]
    if page is not None:
        clauses.append("page = ?")
        params.append(page)
    params.extend([min(limit, 200), offset])
    chunks = conn.execute(
        f"SELECT id, content, page, section, order_index FROM chunks WHERE {' AND '.join(clauses)} "
        "ORDER BY order_index LIMIT ? OFFSET ?", params
    ).fetchall()
    return {"document": dict(row), "chunks": [dict(chunk) for chunk in chunks]}


@router.delete("/documents/{document_id}")
def delete_document(conn: Db, document_id: int) -> dict:
    return {"deleted": library.delete_document(conn, document_id)}


@router.get("/projects/{project_id}/library/search")
def search_library(conn: Db, project_id: int, q: str, limit: int = 8) -> dict:
    project.get_project(conn, project_id)
    results = retrieval.search_chunks(conn, project_id=project_id, query=q, limit=min(limit, 20))
    return {
        "results": [
            {**chunk, "citation": retrieval.citation_for(chunk)} for chunk in results
        ]
    }


@router.get("/projects/{project_id}/notes")
def list_notes(conn: Db, project_id: int) -> dict:
    return {"notes": library.list_notes(conn, project_id)}


@router.post("/projects/{project_id}/notes", status_code=201)
def create_note(conn: Db, project_id: int, payload: NoteCreate) -> dict:
    project.get_project(conn, project_id)
    note_id = library.create_note(
        conn, project_id=project_id, title=payload.title, content=payload.content, kind=payload.kind
    )
    return {"note": dict(conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone())}


@router.delete("/notes/{note_id}")
def delete_note(conn: Db, note_id: int) -> dict:
    return {"deleted": library.delete_note(conn, note_id)}
