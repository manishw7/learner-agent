"""Knowledge-library tools: grounded search, section reading and study notes."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..services import library, memory, retrieval
from .registry import ToolContext, ToolRegistry, ToolSpec


class SearchArgs(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    limit: int = Field(5, ge=1, le=8)


class ReadSectionArgs(BaseModel):
    document_id: int = Field(..., ge=1)
    page: int | None = Field(None, ge=1)
    section: str | None = Field(None, max_length=300)
    query: str | None = Field(None, max_length=300)


class NoteArgs(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    content: str = Field(..., min_length=5, max_length=20000)
    kind: Literal["note", "study_guide", "summary"] = "note"


def search_documents(ctx: ToolContext, args: SearchArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    chunks = retrieval.search_chunks(ctx.conn, project_id=ctx.project_id, query=args.query, limit=args.limit)
    return {
        "ok": True,
        "results": [
            {
                "document_id": chunk["document_id"],
                "document": chunk["document_title"],
                "page": chunk["page"],
                "section": chunk["section"],
                "citation": retrieval.citation_for(chunk),
                "excerpt": chunk["content"][:1200],
                "score": chunk["score"],
            }
            for chunk in chunks
        ],
        "note": "If nothing relevant is returned, say the library does not cover it.",
    }


def read_section(ctx: ToolContext, args: ReadSectionArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    document = ctx.conn.execute(
        "SELECT id, title FROM documents WHERE id = ? AND project_id = ?", (args.document_id, ctx.project_id)
    ).fetchone()
    if not document:
        return {"ok": False, "error": "Document not found in this project"}
    clauses = ["document_id = ?", "project_id = ?"]
    params: list = [args.document_id, ctx.project_id]
    if args.page is not None:
        clauses.append("page = ?")
        params.append(args.page)
    if args.section:
        clauses.append("section LIKE ?")
        params.append(f"%{args.section}%")
    rows = ctx.conn.execute(
        f"SELECT content, page, section, order_index FROM chunks WHERE {' AND '.join(clauses)} "
        "ORDER BY order_index LIMIT 12", params
    ).fetchall()
    if not rows and args.query:
        chunks = retrieval.search_chunks(ctx.conn, project_id=ctx.project_id, query=args.query, limit=6)
        rows = [
            {"content": chunk["content"], "page": chunk["page"], "section": chunk["section"]}
            for chunk in chunks if chunk["document_id"] == args.document_id
        ]
    return {
        "ok": True,
        "document": document["title"],
        "sections": [dict(row) for row in rows],
        "note": "Quote exactly and cite [Document, p.N] or [Document, section].",
    }


def create_note(ctx: ToolContext, args: NoteArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    note_id = library.create_note(
        ctx.conn, project_id=ctx.project_id, title=args.title, content=args.content, kind=args.kind
    )
    memory.add_memory(
        ctx.conn,
        project_id=ctx.project_id,
        layer="semantic",
        content=f"Study note '{args.title}': {args.content[:500]}",
        importance=0.65,
        source="note",
        meta={"note_id": note_id},
    )
    return {"ok": True, "note_id": note_id, "saved": True}


def register(registry: ToolRegistry) -> None:
    registry.register(ToolSpec(
        name="search_documents",
        description="Search the learner's uploaded library and return cited excerpts.",
        input_model=SearchArgs,
        handler=search_documents,
    ))
    registry.register(ToolSpec(
        name="read_document_section",
        description="Read specific pages or sections of an uploaded document.",
        input_model=ReadSectionArgs,
        handler=read_section,
    ))
    registry.register(ToolSpec(
        name="create_study_note",
        description="Save a study note or study guide into the project.",
        input_model=NoteArgs,
        handler=create_note,
        permission="write",
    ))
