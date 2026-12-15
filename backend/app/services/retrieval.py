"""Grounded retrieval over the local knowledge library (chunks + notes)."""
from __future__ import annotations

import re
import sqlite3
from typing import Any

from . import embeddings


def _fts_query(query: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9_]{2,}", query or "")
    return " OR ".join(f'"{token}"*' for token in tokens[:10])


def search_chunks(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    query: str,
    limit: int = 6,
) -> list[dict[str, Any]]:
    query = (query or "").strip()
    if not query:
        return []
    fts_scores: dict[int, float] = {}
    fts_query = _fts_query(query)
    if fts_query:
        try:
            rows = conn.execute(
                "SELECT c.id, bm25(chunk_fts) AS rank FROM chunk_fts "
                "JOIN chunks c ON c.id = chunk_fts.rowid "
                "WHERE chunk_fts MATCH ? AND c.project_id = ?",
                (fts_query, project_id),
            ).fetchall()
            for row in rows:
                fts_scores[int(row["id"])] = 1.0 / (1.0 + abs(float(row["rank"])))
        except sqlite3.OperationalError:
            fts_scores = {}

    chunk_rows = conn.execute(
        "SELECT c.*, d.title AS document_title, d.filename AS document_filename "
        "FROM chunks c JOIN documents d ON d.id = c.document_id "
        "WHERE c.project_id = ? ORDER BY c.id DESC LIMIT 800",
        (project_id,),
    ).fetchall()
    candidates = {int(row["id"]): dict(row) for row in chunk_rows}

    vector_scores: dict[int, float] = {}
    query_vectors = embeddings.embed_texts(conn, [query])
    if query_vectors and candidates:
        from . import ollama

        stored = embeddings.vectors_for_project(conn, "chunk", project_id, model=ollama.embedding_model(conn))
        for chunk_id in candidates:
            if chunk_id in stored:
                vector_scores[chunk_id] = max(0.0, embeddings.cosine(query_vectors[0], stored[chunk_id]))

    max_fts = max(fts_scores.values(), default=0.0) or 1.0
    ranked: list[dict[str, Any]] = []
    for chunk_id, chunk in candidates.items():
        fts = fts_scores.get(chunk_id, 0.0) / max_fts
        vector = vector_scores.get(chunk_id, 0.0)
        if fts == 0 and vector < 0.3:
            continue
        score = 0.5 * fts + 0.5 * vector if vector else fts
        ranked.append({
            "id": chunk_id,
            "document_id": chunk["document_id"],
            "document_title": chunk["document_title"],
            "content": chunk["content"],
            "page": chunk["page"],
            "section": chunk["section"],
            "score": round(score, 4),
            "match": "hybrid" if fts and vector else ("keyword" if fts else "semantic"),
        })
    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked[:limit]


def citation_for(chunk: dict[str, Any]) -> str:
    location = f"p.{chunk['page']}" if chunk.get("page") else (chunk.get("section") or "section unknown")
    return f"[{chunk['document_title']}, {location}]"


def context_for_prompt(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    query: str,
    limit: int = 5,
    max_chars: int = 4500,
) -> str:
    chunks = search_chunks(conn, project_id=project_id, query=query, limit=limit)
    if not chunks:
        return ""
    lines = [
        "Library excerpts (quoted from the learner's own documents). Cite them exactly as shown. "
        "If the answer is not present, say so instead of inventing a citation."
    ]
    used = 0
    for chunk in chunks:
        header = f"\n{citation_for(chunk)}\n"
        body = chunk["content"].strip()
        if used + len(header) + len(body) > max_chars:
            body = body[: max(0, max_chars - used - len(header))]
        lines.append(header + body)
        used += len(header) + len(body)
        if used >= max_chars:
            break
    return "\n".join(lines)


def search_notes(conn: sqlite3.Connection, project_id: int, query: str, limit: int = 10) -> list[dict[str, Any]]:
    like = f"%{query}%"
    rows = conn.execute(
        "SELECT id, project_id, title, kind, created_at FROM notes "
        "WHERE project_id = ? AND (title LIKE ? OR content LIKE ?) ORDER BY updated_at DESC LIMIT ?",
        (project_id, like, like, limit),
    ).fetchall()
    return [dict(row) for row in rows]
