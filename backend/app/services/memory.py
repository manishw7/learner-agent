"""Layered memory engine.

Layers: learner profile, project, episodic, semantic, mistake, procedural.
Retrieval is project-isolated by default; cross-project links must be explicit.
Ranking is deterministic Python (FTS5 + embedding cosine + recency + importance).
"""
from __future__ import annotations

import math
import re
import sqlite3
from datetime import datetime, timezone
from typing import Any, Iterable

from ..db import json_dumps, json_loads, now_iso
from . import embeddings

LAYERS = ("learner", "project", "episodic", "semantic", "mistake", "procedural")
MAX_CONTEXT_CHARS = 4000


def add_memory(
    conn: sqlite3.Connection,
    *,
    project_id: int | None,
    layer: str,
    content: str,
    importance: float = 0.5,
    source: str = "system",
    meta: dict[str, Any] | None = None,
    embed: bool = True,
) -> int:
    if layer not in LAYERS:
        raise ValueError(f"Unknown memory layer: {layer}")
    content = (content or "").strip()
    if not content:
        raise ValueError("Memory content cannot be empty")
    cursor = conn.execute(
        "INSERT INTO memories(project_id, layer, content, importance, source, meta, created_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (project_id, layer, content, max(0.0, min(1.0, importance)), source, json_dumps(meta or {}), now_iso()),
    )
    memory_id = int(cursor.lastrowid)
    if embed:
        embeddings.index_one(conn, "memory", memory_id, project_id, content)
    conn.commit()
    return memory_id


def get_memory(conn: sqlite3.Connection, memory_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
    return _serialize(row) if row else None


def list_memories(
    conn: sqlite3.Connection,
    *,
    project_id: int | None = None,
    layer: str | None = None,
    limit: int = 200,
    include_global: bool = True,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if project_id is not None:
        if include_global:
            clauses.append("(project_id = ? OR (project_id IS NULL AND layer = 'learner'))")
        else:
            clauses.append("project_id = ?")
        params.append(project_id)
    if layer:
        clauses.append("layer = ?")
        params.append(layer)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    rows = conn.execute(
        f"SELECT * FROM memories {where} ORDER BY created_at DESC, id DESC LIMIT ?", params
    ).fetchall()
    return [_serialize(row) for row in rows]


def update_memory(conn: sqlite3.Connection, memory_id: int, content: str | None, importance: float | None) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
    if not row:
        return None
    new_content = content.strip() if content is not None else row["content"]
    new_importance = importance if importance is not None else row["importance"]
    conn.execute(
        "UPDATE memories SET content = ?, importance = ? WHERE id = ?", (new_content, new_importance, memory_id)
    )
    if content is not None and content.strip() != row["content"]:
        embeddings.delete_embedding(conn, "memory", memory_id)
        embeddings.index_one(conn, "memory", memory_id, row["project_id"], new_content)
    conn.commit()
    return get_memory(conn, memory_id)


def delete_memory(conn: sqlite3.Connection, memory_id: int) -> bool:
    cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
    embeddings.delete_embedding(conn, "memory", memory_id)
    conn.commit()
    return cursor.rowcount > 0


def _serialize(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["meta"] = json_loads(data.get("meta"), {})
    return data


def _fts_query(query: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9_]{2,}", query)
    if not tokens:
        return ""
    # Quoted single-token phrases with a prefix marker are safe FTS5 syntax.
    return " OR ".join(f'"{token}"*' for token in tokens[:10])


def _age_days(iso_timestamp: str | None) -> float:
    if not iso_timestamp:
        return 365.0
    try:
        created = datetime.fromisoformat(iso_timestamp)
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - created).total_seconds() / 86400)
    except ValueError:
        return 365.0


def linked_project_ids(conn: sqlite3.Connection, project_id: int) -> list[int]:
    rows = conn.execute(
        "SELECT linked_project_id AS pid FROM project_links WHERE project_id = ? "
        "UNION SELECT project_id AS pid FROM project_links WHERE linked_project_id = ?",
        (project_id, project_id),
    ).fetchall()
    return [int(row["pid"]) for row in rows]


def search(
    conn: sqlite3.Connection,
    *,
    project_id: int | None,
    query: str,
    limit: int = 6,
    layers: Iterable[str] | None = None,
    include_links: bool = False,
    min_score: float = 0.0,
) -> list[dict[str, Any]]:
    """Hybrid memory search scoped to one project (plus global learner memory)."""
    query = (query or "").strip()
    if not query:
        return [
            {**memory, "score": float(memory["importance"]), "match": "recent"}
            for memory in list_memories(conn, project_id=project_id, limit=limit)
        ]

    project_ids = [project_id] if project_id is not None else []
    if project_id is not None and include_links:
        project_ids.extend(linked_project_ids(conn, project_id))
    placeholders = ",".join("?" for _ in project_ids) or "NULL"
    scope = f"(m.project_id IN ({placeholders}) OR (m.project_id IS NULL AND m.layer = 'learner'))"
    scope_params: list[Any] = list(project_ids)

    layer_clause = ""
    layer_params: list[Any] = []
    if layers:
        layer_values = [layer for layer in layers if layer in LAYERS]
        if layer_values:
            layer_clause = f" AND m.layer IN ({','.join('?' for _ in layer_values)})"
            layer_params = layer_values

    fts_scores: dict[int, float] = {}
    fts_query = _fts_query(query)
    if fts_query:
        try:
            rows = conn.execute(
                f"SELECT m.id, bm25(memory_fts) AS rank FROM memory_fts "
                f"JOIN memories m ON m.id = memory_fts.rowid "
                f"WHERE memory_fts MATCH ? AND {scope}{layer_clause}",
                [fts_query, *scope_params, *layer_params],
            ).fetchall()
            for row in rows:
                # bm25 is negative-is-better; map into 0..1.
                fts_scores[int(row["id"])] = 1.0 / (1.0 + abs(float(row["rank"])))
        except sqlite3.OperationalError:
            fts_scores = {}

    candidates: dict[int, dict[str, Any]] = {}
    rows = conn.execute(
        f"SELECT m.* FROM memories m WHERE {scope}{layer_clause} "
        f"ORDER BY m.created_at DESC LIMIT 400",
        [*scope_params, *layer_params],
    ).fetchall()
    for row in rows:
        candidates[int(row["id"])] = _serialize(row)

    vector_scores: dict[int, float] = {}
    query_vectors = embeddings.embed_texts(conn, [query])
    if query_vectors:
        query_vector = query_vectors[0]
        from .embeddings import _from_blob
        from . import ollama

        current_model = ollama.embedding_model(conn)
        stored: dict[int, list[float]] = {}
        for pid in ([None] + project_ids):
            if pid is None:
                global_rows = conn.execute(
                    "SELECT owner_id, vector FROM embeddings WHERE owner_type='memory' AND project_id IS NULL AND model = ?",
                    (current_model,),
                ).fetchall()
                for row in global_rows:
                    stored[int(row["owner_id"])] = _from_blob(row["vector"])
            else:
                stored.update(embeddings.vectors_for_project(conn, "memory", pid, model=current_model))
        for memory_id in candidates:
            if memory_id in stored:
                vector_scores[memory_id] = max(0.0, embeddings.cosine(query_vector, stored[memory_id]))

    max_fts = max(fts_scores.values(), default=0.0) or 1.0
    ranked: list[dict[str, Any]] = []
    linked_ids = set(linked_project_ids(conn, project_id)) if (project_id is not None and include_links) else set()
    for memory_id, memory in candidates.items():
        fts = fts_scores.get(memory_id, 0.0) / max_fts
        vector = vector_scores.get(memory_id, 0.0)
        recency = math.exp(-_age_days(memory["created_at"]) / 60.0)
        importance = float(memory.get("importance") or 0.5)
        score = 0.45 * fts + 0.40 * vector + 0.10 * recency + 0.05 * importance
        if fts == 0 and vector < 0.25:
            continue
        if score < min_score:
            continue
        match = "hybrid" if fts and vector else ("keyword" if fts else "semantic")
        if memory["project_id"] == project_id:
            scope = "project"
        elif memory["project_id"] in linked_ids:
            scope = "linked_project"
        elif memory["project_id"] is None:
            scope = "global_learner"
        else:
            scope = "other_project"
        ranked.append({
            **memory,
            "score": round(score, 4),
            "match": match,
            "explain": {
                "fts": round(fts, 4),
                "vector": round(vector, 4),
                "recency": round(recency, 4),
                "importance": round(importance, 4),
                "weights": {"fts": 0.45, "vector": 0.40, "recency": 0.10, "importance": 0.05},
                "project_scope": scope,
                "match": match,
                "score": round(score, 4),
            },
        })
    ranked.sort(key=lambda item: item["score"], reverse=True)
    top = ranked[:limit]
    if top:
        stamp = now_iso()
        conn.executemany("UPDATE memories SET last_used_at = ? WHERE id = ?", [(stamp, m["id"]) for m in top])
        conn.commit()
    return top


def context_for_prompt(
    conn: sqlite3.Connection,
    *,
    project_id: int | None,
    query: str,
    limit: int = 6,
    include_links: bool = False,
) -> str:
    results = search(conn, project_id=project_id, query=query, limit=limit, include_links=include_links)
    if not results:
        return ""
    lines = ["Relevant memories (retrieved locally; may be incomplete):"]
    used = 0
    for memory in results:
        line = f"- [{memory['layer']}] {memory['content']}"
        if used + len(line) > MAX_CONTEXT_CHARS:
            break
        lines.append(line)
        used += len(line)
    return "\n".join(lines)


def profile(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM learner_profile WHERE id = 1").fetchone()
    data = dict(row)
    data["preferences"] = json_loads(data.get("preferences"), {})
    data["goals"] = json_loads(data.get("goals"), [])
    return data


def update_profile(conn: sqlite3.Connection, display_name: str | None = None, preferences: dict[str, Any] | None = None) -> dict[str, Any]:
    current = profile(conn)
    name = display_name if display_name is not None else current["display_name"]
    prefs = json_dumps(preferences) if preferences is not None else json_dumps(current["preferences"])
    conn.execute(
        "UPDATE learner_profile SET display_name = ?, preferences = ?, updated_at = ? WHERE id = 1",
        (name, prefs, now_iso()),
    )
    conn.commit()
    return profile(conn)
