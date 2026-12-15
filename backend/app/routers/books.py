"""Book, chapter, section, progress and export endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, Response

from ..deps import Db
from ..services import books, teaching

router = APIRouter(prefix="/api", tags=["books"])


class BookCreate(BaseModel):
    document_ids: list[int] = Field(..., min_length=1, max_length=20)
    title: str = Field("", max_length=200)
    extra_instructions: str = Field("", max_length=2000)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class SectionUpdate(BaseModel):
    content: str = Field(..., min_length=1, max_length=200_000)


class ChapterGenerate(BaseModel):
    limit: int = Field(3, ge=1, le=5)


class ReadMark(BaseModel):
    section_id: int


class ChapterChat(BaseModel):
    chapter_id: int
    message: str = Field(..., min_length=1, max_length=10000)
    hint_level: int = Field(0, ge=0, le=4)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


@router.get("/projects/{project_id}/books")
def list_books(conn: Db, project_id: int) -> dict:
    return {"books": books.list_books(conn, project_id)}


@router.post("/projects/{project_id}/books", status_code=201)
def create_book(conn: Db, project_id: int, payload: BookCreate) -> dict:
    return {"book": books.create_book(
        conn, project_id, document_ids=payload.document_ids, title=payload.title,
        extra_instructions=payload.extra_instructions, reasoning=payload.reasoning_mode,
    )}


@router.get("/books/{book_id}")
def get_book(conn: Db, book_id: int) -> dict:
    return {"book": books.get_book(conn, book_id)}


@router.delete("/books/{book_id}")
def delete_book(conn: Db, book_id: int, confirm: bool = False) -> dict:
    if not confirm:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="Pass confirm=true to delete this book.")
    return {"deleted": books.delete_book(conn, book_id)}


@router.post("/book-sections/{section_id}/generate")
def generate_section(conn: Db, section_id: int) -> dict:
    return {"section": books.generate_section(conn, section_id)}


@router.post("/book-chapters/{chapter_id}/generate")
def generate_chapter(conn: Db, chapter_id: int, payload: ChapterGenerate) -> dict:
    return {"sections": books.generate_chapter(conn, chapter_id, payload.limit)}


@router.patch("/book-sections/{section_id}")
def update_section(conn: Db, section_id: int, payload: SectionUpdate) -> dict:
    return {"section": books.update_section(conn, section_id, payload.content)}


@router.post("/books/{book_id}/read")
def mark_read(conn: Db, book_id: int, payload: ReadMark) -> dict:
    return books.mark_read(conn, book_id, payload.section_id)


@router.get("/books/{book_id}/export")
def export_book(conn: Db, book_id: int) -> Response:
    content = books.export_markdown(conn, book_id)
    return Response(
        content=content,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="learner-book-{book_id}.md"'},
    )


@router.post("/books/{book_id}/mastery-path", status_code=201)
def link_mastery(conn: Db, book_id: int) -> dict:
    return {"path": books.link_mastery_path(conn, book_id)}


@router.post("/books/{book_id}/chat", status_code=201)
def chapter_chat(conn: Db, book_id: int, payload: ChapterChat) -> dict:
    book = books.get_book(conn, book_id, include_content=False)
    chapter = next((item for item in book["chapters"] if item["id"] == payload.chapter_id), None)
    if not chapter:
        raise ValueError("Chapter not found in this book")
    session = teaching.create_session(
        conn, book["project_id"], mode="research", title=f"Book chat: {chapter['title']}",
        context={"book_id": book_id, "chapter_id": payload.chapter_id},
    )
    result = teaching.send_message(
        conn, session["id"], payload.message,
        hint_level=payload.hint_level, reasoning_mode=payload.reasoning_mode,
    )
    return {"session_id": session["id"], "message": result["message"]}
