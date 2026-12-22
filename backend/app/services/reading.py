"""Immersive reading state: progress, highlights, in-document search."""
from __future__ import annotations

from ..errors import NotFoundError

import sqlite3
from pathlib import Path
from typing import Any

from ..db import now_iso
from . import library


class ReadingError(ValueError):
    pass


def _document(conn: sqlite3.Connection, project_id: int, document_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM documents WHERE id = ? AND project_id = ?", (document_id, project_id)
    ).fetchone()
    if not row:
        raise NotFoundError("Document not found in this project")
    return row


def get_session(conn: sqlite3.Connection, project_id: int, document_id: int) -> dict[str, Any]:
    document = _document(conn, project_id, document_id)
    row = conn.execute(
        "SELECT * FROM reading_sessions WHERE project_id = ? AND document_id = ?", (project_id, document_id)
    ).fetchone()
    if not row:
        conn.execute(
            "INSERT INTO reading_sessions(project_id, document_id, updated_at) VALUES(?,?,?)",
            (project_id, document_id, now_iso()),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM reading_sessions WHERE project_id = ? AND document_id = ?", (project_id, document_id)
        ).fetchone()
    total_chunks = conn.execute("SELECT COUNT(*) FROM chunks WHERE document_id = ?", (document_id,)).fetchone()[0]
    pages = [item[0] for item in conn.execute(
        "SELECT DISTINCT page FROM chunks WHERE document_id = ? AND page IS NOT NULL ORDER BY page", (document_id,)
    ).fetchall()]
    highlights = conn.execute(
        "SELECT * FROM reading_highlights WHERE document_id = ? ORDER BY id DESC", (document_id,)
    ).fetchall()
    data = dict(row)
    data.update({
        "document": {key: document[key] for key in ("id", "title", "filename", "ext", "pages", "status", "error")},
        "total_chunks": total_chunks,
        "pages": pages,
        "highlights": [dict(item) for item in highlights],
        "can_embed_pdf": document["ext"] == ".pdf",
    })
    return data


def chunks(
    conn: sqlite3.Connection,
    project_id: int,
    document_id: int,
    *,
    page: int | None = None,
    limit: int = 60,
    offset: int = 0,
) -> dict[str, Any]:
    _document(conn, project_id, document_id)
    clauses = ["document_id = ?"]
    params: list[Any] = [document_id]
    if page is not None:
        clauses.append("page = ?")
        params.append(page)
    params.extend([max(1, min(limit, 200)), max(0, offset)])
    rows = conn.execute(
        f"SELECT id, content, page, section, order_index FROM chunks WHERE {' AND '.join(clauses)} "
        "ORDER BY order_index LIMIT ? OFFSET ?", params
    ).fetchall()
    total = conn.execute(
        f"SELECT COUNT(*) FROM chunks WHERE {' AND '.join(clauses)}", params[:-2]
    ).fetchone()[0]
    return {"chunks": [dict(row) for row in rows], "total": total, "page": page, "offset": offset}


def search(conn: sqlite3.Connection, project_id: int, document_id: int, query: str, limit: int = 20) -> list[dict[str, Any]]:
    _document(conn, project_id, document_id)
    from .retrieval import _fts_query

    fts = _fts_query(query)
    if not fts:
        return []
    try:
        rows = conn.execute(
            "SELECT c.id, c.content, c.page, c.section, bm25(chunk_fts) AS rank FROM chunk_fts "
            "JOIN chunks c ON c.id = chunk_fts.rowid "
            "WHERE chunk_fts MATCH ? AND c.document_id = ? ORDER BY rank LIMIT ?",
            (fts, document_id, max(1, min(limit, 50))),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    return [{**dict(row), "rank": round(float(row["rank"]), 4)} for row in rows]


def update_progress(
    conn: sqlite3.Connection, project_id: int, document_id: int, *, chunk_id: int | None = None, page: int | None = None
) -> dict[str, Any]:
    _document(conn, project_id, document_id)
    progress = 0.0
    if chunk_id is not None:
        chunk = conn.execute(
            "SELECT order_index FROM chunks WHERE id = ? AND document_id = ?", (chunk_id, document_id)
        ).fetchone()
        if not chunk:
            raise NotFoundError("Chunk not found in this document")
        total = conn.execute("SELECT COUNT(*) FROM chunks WHERE document_id = ?", (document_id,)).fetchone()[0]
        progress = round((int(chunk["order_index"]) + 1) / max(1, total), 3)
    elif page is not None:
        page_row = conn.execute(
            "SELECT MAX(order_index) AS idx FROM chunks WHERE document_id = ? AND page = ?", (document_id, page)
        ).fetchone()
        if page_row and page_row["idx"] is not None:
            total = conn.execute("SELECT COUNT(*) FROM chunks WHERE document_id = ?", (document_id,)).fetchone()[0]
            progress = round((int(page_row["idx"]) + 1) / max(1, total), 3)
    conn.execute(
        "UPDATE reading_sessions SET last_page = COALESCE(?, last_page), last_chunk_id = COALESCE(?, last_chunk_id), "
        "progress = MAX(progress, ?), updated_at = ? WHERE project_id = ? AND document_id = ?",
        (page, chunk_id, progress, now_iso(), project_id, document_id),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM reading_sessions WHERE project_id = ? AND document_id = ?", (project_id, document_id)
    ).fetchone()
    return dict(row)


def add_highlight(
    conn: sqlite3.Connection, project_id: int, document_id: int, *,
    selected_text: str, chunk_id: int | None = None, page: int | None = None, note: str = "",
) -> dict[str, Any]:
    _document(conn, project_id, document_id)
    selected = (selected_text or "").strip()
    if len(selected) < 2:
        raise ReadingError("Select some text first")
    cursor = conn.execute(
        "INSERT INTO reading_highlights(project_id, document_id, chunk_id, page, selected_text, note, created_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (project_id, document_id, chunk_id, page, selected[:8000], note[:2000], now_iso()),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM reading_highlights WHERE id = ?", (cursor.lastrowid,)).fetchone())


def delete_highlight(conn: sqlite3.Connection, highlight_id: int) -> bool:
    cursor = conn.execute("DELETE FROM reading_highlights WHERE id = ?", (highlight_id,))
    conn.commit()
    return cursor.rowcount > 0


def stored_file(conn: sqlite3.Connection, document_id: int) -> tuple[Path, str, str]:
    row = conn.execute("SELECT stored_path, ext, title FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        raise NotFoundError("Document not found")
    path = library.stored_document_path(row["stored_path"])
    if not path.exists():
        raise ReadingError("The stored file is missing")
    return path, row["ext"], row["title"]
