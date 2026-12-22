"""Interactive study books generated from the learner's own library.

Outline and sections are generated in small, separate model calls so a large
book never has to fit in one context window. Citations are validated in Python
against the excerpts that were actually supplied.
"""
from __future__ import annotations

from ..errors import NotFoundError

import re
import sqlite3
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import llm, memory, project, retrieval

OUTLINE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "chapters": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "summary": {"type": "string"},
                    "sections": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"title": {"type": "string"}, "focus": {"type": "string"}},
                            "required": ["title", "focus"],
                        },
                    },
                },
                "required": ["title", "summary", "sections"],
            },
        },
    },
    "required": ["title", "description", "chapters"],
}

SECTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "content": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
        "key_points": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["content", "citations", "key_points"],
}


class BookError(ValueError):
    pass


def _source_documents(conn: sqlite3.Connection, project_id: int, document_ids: list[int]) -> list[sqlite3.Row]:
    if not document_ids:
        raise BookError("Choose at least one document from this project's library")
    placeholders = ",".join("?" for _ in document_ids)
    rows = conn.execute(
        f"SELECT id, title, filename FROM documents WHERE project_id = ? AND id IN ({placeholders})",
        (project_id, *document_ids),
    ).fetchall()
    if len(rows) != len(set(document_ids)):
        raise BookError("One or more documents do not belong to this project")
    return rows


def create_book(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    document_ids: list[int],
    title: str = "",
    extra_instructions: str = "",
    reasoning: str | None = None,
) -> dict[str, Any]:
    sources = _source_documents(conn, project_id, document_ids)
    proj = project.get_project(conn, project_id)
    material_parts = []
    for document in sources:
        chunks = conn.execute(
            "SELECT content, page, section FROM chunks WHERE document_id = ? ORDER BY order_index LIMIT 3",
            (document["id"],),
        ).fetchall()
        excerpt = "\n".join(chunk["content"][:900] for chunk in chunks)
        material_parts.append(f"Document: {document['title']}\n{excerpt}")
    prompt = "\n\n".join(part for part in [
        project.snapshot_for_prompt(conn, project_id),
        "Library material:\n\n" + "\n\n".join(material_parts)[:9000],
        f"Create a structured learning book covering the important concepts in these materials"
        + (f" titled '{title}'" if title else "") + ".",
        "Use 3-8 chapters, each with 2-5 sections. Each section needs a short title and a focus sentence. "
        "Order chapters by prerequisite. Do not copy the documents verbatim; design a learning sequence.",
        extra_instructions,
        "Return JSON matching the schema.",
    ] if part)
    data = llm.chat_json(
        conn, prompt,
        system="You design compact study books from a learner's own materials. Stay faithful to the material.",
        schema=OUTLINE_SCHEMA, temperature=0.5, num_predict=3000, reasoning=reasoning,
    )
    chapters = (data.get("chapters") or [])[:10]
    if not chapters:
        raise llm.LLMError("The model returned a book without chapters")
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO books(project_id, title, description, source_document_ids, toc, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (
            project_id,
            str(data.get("title") or title or f"Study book: {proj['name']}")[:200],
            str(data.get("description") or "")[:3000],
            json_dumps(document_ids),
            json_dumps([str(chapter.get("title") or "") for chapter in chapters]),
            stamp, stamp,
        ),
    )
    book_id = int(cursor.lastrowid)
    for chapter_index, chapter in enumerate(chapters):
        chapter_cursor = conn.execute(
            "INSERT INTO book_chapters(book_id, project_id, title, summary, order_index, created_at) VALUES(?,?,?,?,?,?)",
            (book_id, project_id, str(chapter.get("title") or f"Chapter {chapter_index + 1}")[:200],
             str(chapter.get("summary") or "")[:2000], chapter_index, stamp),
        )
        for section_index, section in enumerate((chapter.get("sections") or [])[:6]):
            conn.execute(
                "INSERT INTO book_sections(chapter_id, book_id, project_id, title, order_index, updated_at) "
                "VALUES(?,?,?,?,?,?)",
                (int(chapter_cursor.lastrowid), book_id, project_id,
                 str(section.get("title") or f"Section {section_index + 1}")[:200], section_index, stamp),
            )
    conn.execute(
        "INSERT INTO book_progress(book_id, sections_read, updated_at) VALUES(?,0,?)", (book_id, stamp)
    )
    conn.commit()
    memory.add_memory(
        conn, project_id=project_id, layer="project",
        content=f"Interactive book '{data.get('title') or title}' created from {len(sources)} document(s).",
        importance=0.7, source="book", meta={"book_id": book_id},
    )
    return get_book(conn, book_id, include_content=False)


def get_book(conn: sqlite3.Connection, book_id: int, include_content: bool = True) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if not row:
        raise NotFoundError("Book not found")
    book = dict(row)
    book["source_document_ids"] = json_loads(book["source_document_ids"], [])
    book["toc"] = json_loads(book["toc"], [])
    progress = conn.execute("SELECT * FROM book_progress WHERE book_id = ?", (book_id,)).fetchone()
    chapters = []
    total_sections = 0
    ready_sections = 0
    for chapter in conn.execute("SELECT * FROM book_chapters WHERE book_id = ? ORDER BY order_index", (book_id,)).fetchall():
        item = dict(chapter)
        sections = []
        for section in conn.execute("SELECT * FROM book_sections WHERE chapter_id = ? ORDER BY order_index", (chapter["id"],)).fetchall():
            section_data = dict(section)
            section_data["citations"] = json_loads(section_data["citations"], [])
            if not include_content:
                section_data.pop("content", None)
            sections.append(section_data)
            total_sections += 1
            if section_data["status"] == "ready":
                ready_sections += 1
        item["sections"] = sections
        chapters.append(item)
    book["chapters"] = chapters
    book["progress"] = {
        "sections_read": progress["sections_read"] if progress else 0,
        "last_section_id": progress["last_section_id"] if progress else None,
        "total_sections": total_sections,
        "ready_sections": ready_sections,
        "ratio": round((progress["sections_read"] if progress else 0) / max(1, total_sections), 3),
    }
    return book


def list_books(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT b.*, (SELECT COUNT(*) FROM book_sections s WHERE s.book_id = b.id) AS section_count, "
        "(SELECT COUNT(*) FROM book_sections s WHERE s.book_id = b.id AND s.status = 'ready') AS ready_count, "
        "(SELECT COALESCE(p.sections_read, 0) FROM book_progress p WHERE p.book_id = b.id) AS sections_read "
        "FROM books b WHERE b.project_id = ? ORDER BY b.id DESC", (project_id,)
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["toc"] = json_loads(item["toc"], [])
        item["source_document_ids"] = json_loads(item["source_document_ids"], [])
        result.append(item)
    return result


def _book_sources(conn: sqlite3.Connection, book: sqlite3.Row) -> list[dict[str, Any]]:
    document_ids = json_loads(book["source_document_ids"], [])
    if not document_ids:
        return []
    placeholders = ",".join("?" for _ in document_ids)
    rows = conn.execute(
        f"SELECT id, title FROM documents WHERE id IN ({placeholders})", document_ids
    ).fetchall()
    return [dict(row) for row in rows]


def generate_section(conn: sqlite3.Connection, section_id: int, reasoning: str | None = None) -> dict[str, Any]:
    section = conn.execute("SELECT * FROM book_sections WHERE id = ?", (section_id,)).fetchone()
    if not section:
        raise NotFoundError("Section not found")
    chapter = conn.execute("SELECT * FROM book_chapters WHERE id = ?", (section["chapter_id"],)).fetchone()
    book = conn.execute("SELECT * FROM books WHERE id = ?", (section["book_id"],)).fetchone()
    sources = _book_sources(conn, book)
    document_ids = {source["id"] for source in sources}
    query = f"{book['title']} {chapter['title']} {section['title']} {chapter['summary']}"
    retrieved = retrieval.search_chunks(conn, project_id=section["project_id"], query=query, limit=10)
    chosen = [chunk for chunk in retrieved if chunk["document_id"] in document_ids][:5]
    if not chosen:
        for document_id in document_ids:
            row = conn.execute(
                "SELECT c.id, c.content, c.page, c.section, c.document_id, d.title AS document_title "
                "FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.document_id = ? "
                "ORDER BY c.order_index LIMIT 2", (document_id,)
            ).fetchall()
            chosen.extend(dict(item) for item in row)
    if not chosen:
        raise BookError("The selected documents have no extracted text to ground this section")
    excerpts = []
    source_map: dict[str, dict[str, Any]] = {}
    for index, chunk in enumerate(chosen[:5], start=1):
        marker = f"S{index}"
        location = f"p.{chunk['page']}" if chunk.get("page") else (chunk.get("section") or "section unknown")
        source_map[marker] = {
            "document_id": chunk["document_id"], "title": chunk["document_title"],
            "page": chunk.get("page"), "section": chunk.get("section"), "location": location,
        }
        excerpts.append(f"[{marker}] {chunk['document_title']}, {location}\n{chunk['content'][:1300]}")
    prompt = "\n\n".join([
        f"Book: {book['title']} · Chapter: {chapter['title']} · Section: {section['title']}",
        f"Chapter summary: {chapter['summary']}",
        "Sources supplied (cite with the exact markers in square brackets):\n\n" + "\n\n".join(excerpts),
        "Write this section as Markdown, 300-600 words: short intro, the core idea, one worked example, "
        "one common misconception, and one check question with its answer.",
        "Use [S1] style markers only for claims supported by that source. If something is general knowledge "
        "not covered by the sources, say 'General knowledge (not in your sources):' before it and do not cite.",
        "Never invent a citation. citations must list only the markers you actually used. "
        "Return JSON with content, citations and key_points.",
    ])
    conn.execute("UPDATE book_sections SET status = 'generating' WHERE id = ?", (section_id,))
    conn.commit()
    try:
        data = llm.chat_json(
            conn, prompt,
            system="You are a careful textbook author grounded in the learner's own sources.",
            schema=SECTION_SCHEMA, temperature=0.5, num_predict=3000, reasoning=reasoning,
        )
    except Exception:
        conn.execute("UPDATE book_sections SET status = 'error' WHERE id = ?", (section_id,))
        conn.commit()
        raise
    content = str(data.get("content") or "").strip()
    if not content:
        conn.execute("UPDATE book_sections SET status = 'error' WHERE id = ?", (section_id,))
        conn.commit()
        raise llm.LLMError("The model returned an empty section")
    requested = [str(marker) for marker in (data.get("citations") or [])]
    markers_in_content = re.findall(r"\[(S\d+)\]", content)
    used = [marker for marker in source_map if marker in set(requested) | set(markers_in_content)]
    dropped = [marker for marker in set(requested) | set(markers_in_content) if marker not in source_map]
    for marker, source in source_map.items():
        citation = f"[{source['title']}, {source['location']}]"
        content = content.replace(f"[{marker}]", citation)
    used_sources = [source_map[marker] for marker in used]
    if dropped:
        content += f"\n\n> Note: {len(dropped)} model citation marker(s) were removed because they did not match supplied sources."
    if not used_sources:
        content += "\n\n> Note: the model did not cite any supplied source in this section. Treat factual claims with care."
    key_points = [str(point)[:300] for point in (data.get("key_points") or [])][:6]
    if key_points:
        content += "\n\n### Key points\n" + "\n".join(f"- {point}" for point in key_points)
    conn.execute(
        "UPDATE book_sections SET content = ?, citations = ?, status = 'ready', updated_at = ? WHERE id = ?",
        (content, json_dumps(used_sources), now_iso(), section_id),
    )
    conn.execute("UPDATE books SET status = 'generating', updated_at = ? WHERE id = ?", (now_iso(), section["book_id"]))
    conn.commit()
    refreshed = conn.execute("SELECT * FROM book_sections WHERE id = ?", (section_id,)).fetchone()
    result = dict(refreshed)
    result["citations"] = json_loads(result["citations"], [])
    return result


def generate_chapter(conn: sqlite3.Connection, chapter_id: int, limit: int = 3) -> list[dict[str, Any]]:
    sections = conn.execute(
        "SELECT id FROM book_sections WHERE chapter_id = ? AND status != 'ready' ORDER BY order_index LIMIT ?",
        (chapter_id, max(1, min(limit, 5))),
    ).fetchall()
    results = []
    for section in sections:
        results.append(generate_section(conn, section["id"]))
    return results


def update_section(conn: sqlite3.Connection, section_id: int, content: str) -> dict[str, Any]:
    conn.execute(
        "UPDATE book_sections SET content = ?, status = 'ready', updated_at = ? WHERE id = ?",
        (content[:200_000], now_iso(), section_id),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM book_sections WHERE id = ?", (section_id,)).fetchone()
    if not row:
        raise NotFoundError("Section not found")
    result = dict(row)
    result["citations"] = json_loads(result["citations"], [])
    return result


def mark_read(conn: sqlite3.Connection, book_id: int, section_id: int) -> dict[str, Any]:
    total = conn.execute("SELECT COUNT(*) FROM book_sections WHERE book_id = ?", (book_id,)).fetchone()[0]
    read = conn.execute(
        "SELECT COUNT(*) FROM book_sections WHERE book_id = ? AND id <= ?", (book_id, section_id)
    ).fetchone()[0]
    conn.execute(
        "INSERT INTO book_progress(book_id, last_section_id, sections_read, updated_at) VALUES(?,?,?,?) "
        "ON CONFLICT(book_id) DO UPDATE SET last_section_id = excluded.last_section_id, "
        "sections_read = excluded.sections_read, updated_at = excluded.updated_at",
        (book_id, section_id, min(read, total), now_iso()),
    )
    conn.commit()
    return {"book_id": book_id, "sections_read": min(read, total), "total": total}


def delete_book(conn: sqlite3.Connection, book_id: int) -> bool:
    cursor = conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    conn.commit()
    return cursor.rowcount > 0


def export_markdown(conn: sqlite3.Connection, book_id: int) -> str:
    book = get_book(conn, book_id, include_content=True)
    lines = [f"# {book['title']}", "", book["description"], ""]
    for chapter in book["chapters"]:
        lines += [f"## {chapter['title']}", "", chapter["summary"], ""]
        for section in chapter["sections"]:
            lines += [f"### {section['title']}", "", section.get("content") or "_Not generated yet._", ""]
            for citation in section.get("citations", []):
                lines.append(f"> Source: {citation['title']}, {citation['location']}")
            lines.append("")
    return "\n".join(lines)


def link_mastery_path(conn: sqlite3.Connection, book_id: int) -> dict[str, Any]:
    from . import mastery

    book = get_book(conn, book_id, include_content=False)
    nodes = []
    previous = ""
    for chapter in book["chapters"]:
        nodes.append({
            "name": chapter["title"],
            "explanation": chapter["summary"] or f"Book chapter: {chapter['title']}",
            "kind": "concept",
            "objectives": [section["title"] for section in chapter["sections"]][:6],
            "prerequisites": [previous] if previous else [],
        })
        previous = chapter["title"]
    path = mastery.create_from_outline(
        conn, book["project_id"], title=f"Mastery: {book['title']}",
        objective=f"Master the material in the book '{book['title']}'", nodes=nodes,
    )
    return path


__all__ = [
    "BookError", "create_book", "delete_book", "export_markdown", "generate_chapter",
    "generate_section", "get_book", "link_mastery_path", "list_books", "mark_read", "update_section",
]
