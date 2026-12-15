"""Local embeddings via Ollama (EmbeddingGemma) with graceful degradation.

If the model is unavailable, callers keep working with FTS5 keyword search;
nothing silently falls back to a cloud provider.
"""
from __future__ import annotations

import sqlite3
from array import array
from typing import Iterable

from ..db import get_setting, now_iso
from . import ollama


def _to_blob(vector: Iterable[float]) -> bytes:
    values = array("f", vector)
    return values.tobytes()


def _from_blob(blob: bytes) -> list[float]:
    values = array("f")
    values.frombytes(blob)
    return values.tolist()


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / ((norm_a ** 0.5) * (norm_b ** 0.5))


def embeddings_enabled(conn: sqlite3.Connection) -> bool:
    return (get_setting(conn, "embeddings_enabled", "true") or "true") == "true"


def embed_texts(conn: sqlite3.Connection, texts: list[str]) -> list[list[float]] | None:
    """Return embeddings, or None when embeddings are disabled/unavailable."""
    if not texts or not embeddings_enabled(conn):
        return None
    try:
        return ollama.embed(conn, texts)
    except ollama.OllamaError:
        return None


def store_embedding(
    conn: sqlite3.Connection,
    owner_type: str,
    owner_id: int,
    project_id: int | None,
    vector: list[float],
    model: str,
) -> None:
    conn.execute(
        "INSERT INTO embeddings(owner_type, owner_id, project_id, model, dim, vector, created_at) "
        "VALUES(?,?,?,?,?,?,?) ON CONFLICT(owner_type, owner_id) DO UPDATE SET "
        "vector = excluded.vector, model = excluded.model, dim = excluded.dim, created_at = excluded.created_at",
        (owner_type, owner_id, project_id, model, len(vector), _to_blob(vector), now_iso()),
    )


def index_one(conn: sqlite3.Connection, owner_type: str, owner_id: int, project_id: int | None, text: str) -> bool:
    vectors = embed_texts(conn, [text])
    if not vectors:
        return False
    store_embedding(conn, owner_type, owner_id, project_id, vectors[0], ollama.embedding_model(conn))
    return True


def vector_for(conn: sqlite3.Connection, owner_type: str, owner_id: int) -> list[float] | None:
    row = conn.execute(
        "SELECT vector FROM embeddings WHERE owner_type = ? AND owner_id = ?", (owner_type, owner_id)
    ).fetchone()
    return _from_blob(row["vector"]) if row else None


def vectors_for_project(
    conn: sqlite3.Connection, owner_type: str, project_id: int, model: str | None = None
) -> dict[int, list[float]]:
    if model:
        rows = conn.execute(
            "SELECT owner_id, vector FROM embeddings WHERE owner_type = ? AND project_id = ? AND model = ?",
            (owner_type, project_id, model),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT owner_id, vector FROM embeddings WHERE owner_type = ? AND project_id = ?",
            (owner_type, project_id),
        ).fetchall()
    return {row["owner_id"]: _from_blob(row["vector"]) for row in rows}


def delete_embedding(conn: sqlite3.Connection, owner_type: str, owner_id: int) -> None:
    conn.execute("DELETE FROM embeddings WHERE owner_type = ? AND owner_id = ?", (owner_type, owner_id))
