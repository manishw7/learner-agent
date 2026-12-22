"""Mastery Path engine.

A Mastery Path is a prerequisite graph of knowledge points. Qwen drafts and
explains; Python owns the graph, the mastery arithmetic, status and persistence.

Inspired by DeepTutor's Mastery Path concept (see docs/DEEPTUTOR_ARCHITECTURE_REVIEW.md),
independently implemented on Learner Agent's SQLite schema.
"""
from __future__ import annotations

from ..errors import NotFoundError

import sqlite3
from datetime import datetime, timezone
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import llm, memory, project, retrieval

NODE_KINDS = ("memory", "concept", "procedure", "design")
STATUSES = ("not_started", "learning", "needs_revision", "demonstrated", "verified")
ADVANCED_STATUSES = ("demonstrated", "verified")

# Recency-weighted accuracy. A single lucky answer cannot unlock a point.
_RECENCY_WEIGHTS = (0.5, 0.7, 0.85, 0.95, 1.0)
_CONFIDENCE_CAP = {1: 0.5, 2: 0.8}

MASTERY_OUTLINE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "objective": {"type": "string"},
        "nodes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "explanation": {"type": "string"},
                    "kind": {"type": "string", "enum": list(NODE_KINDS)},
                    "objectives": {"type": "array", "items": {"type": "string"}},
                    "related": {"type": "array", "items": {"type": "string"}},
                    "resources": {"type": "array", "items": {"type": "string"}},
                    "diagnostic_question": {"type": "string"},
                    "prerequisites": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["name", "explanation", "kind", "objectives", "prerequisites"],
            },
        },
    },
    "required": ["title", "objective", "nodes"],
}

MASTERY_SYSTEM = (
    "You design mastery-based learning graphs. Break a subject into 10-24 knowledge points that are small "
    "enough to master individually. Prerequisites must form a directed acyclic graph and reference node names "
    "exactly. Do not include the learner's private data in generated content. Return only the requested JSON."
)


def compute_mastery(scores: list[float]) -> float:
    if not scores:
        return 0.0
    recent = [max(0.0, min(1.0, float(score))) for score in scores[-len(_RECENCY_WEIGHTS):]]
    weights = _RECENCY_WEIGHTS[-len(recent):]
    value = sum(score * weight for score, weight in zip(recent, weights)) / sum(weights)
    return round(min(value, _CONFIDENCE_CAP.get(len(recent), 1.0)), 4)


def _status_from_evidence(scores: list[float], evidences: list[sqlite3.Row]) -> tuple[str, float, int]:
    estimate = compute_mastery(scores)
    verified = int(any(
        row["kind"] == "assessment" and row["independent"] and float(row["score"]) >= 0.7
        for row in evidences
    ))
    if verified:
        return "verified", estimate, 1
    if not evidences:
        return "not_started", estimate, 0
    last = float(evidences[-1]["score"])
    if estimate >= 0.7:
        status = "demonstrated"
    elif last < 0.4 and len(evidences) >= 2:
        status = "needs_revision"
    else:
        status = "learning"
    return status, estimate, 0


def _serialize_node(row: sqlite3.Row, prerequisites: list[dict[str, Any]], dependents: list[dict[str, Any]]) -> dict[str, Any]:
    node = dict(row)
    for key in ("objectives", "related", "resources"):
        node[key] = json_loads(node[key], [])
    locked = any(prerequisite["status"] not in ADVANCED_STATUSES for prerequisite in prerequisites)
    node["prerequisites"] = prerequisites
    node["dependents"] = dependents
    node["locked"] = locked and not node["learner_override"]
    return node


def _prerequisite_map(conn: sqlite3.Connection, path_id: int) -> dict[int, list[dict[str, Any]]]:
    rows = conn.execute(
        "SELECT e.to_node_id AS node_id, n.id, n.name, n.status FROM mastery_edges e "
        "JOIN mastery_nodes n ON n.id = e.from_node_id WHERE e.path_id = ? ORDER BY n.order_index",
        (path_id,),
    ).fetchall()
    result: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        result.setdefault(int(row["node_id"]), []).append({"id": row["id"], "name": row["name"], "status": row["status"]})
    return result


def _dependent_map(conn: sqlite3.Connection, path_id: int) -> dict[int, list[dict[str, Any]]]:
    rows = conn.execute(
        "SELECT e.from_node_id AS node_id, n.id, n.name, n.status FROM mastery_edges e "
        "JOIN mastery_nodes n ON n.id = e.to_node_id WHERE e.path_id = ? ORDER BY n.order_index",
        (path_id,),
    ).fetchall()
    result: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        result.setdefault(int(row["node_id"]), []).append({"id": row["id"], "name": row["name"], "status": row["status"]})
    return result


def get_path(conn: sqlite3.Connection, path_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM mastery_paths WHERE id = ?", (path_id,)).fetchone()
    if not row:
        raise NotFoundError("Mastery path not found")
    prerequisites = _prerequisite_map(conn, path_id)
    dependents = _dependent_map(conn, path_id)
    nodes = [
        _serialize_node(node, prerequisites.get(node["id"], []), dependents.get(node["id"], []))
        for node in conn.execute("SELECT * FROM mastery_nodes WHERE path_id = ? ORDER BY order_index, id", (path_id,)).fetchall()
    ]
    edges = [
        {"from": edge["from_node_id"], "to": edge["to_node_id"]}
        for edge in conn.execute("SELECT from_node_id, to_node_id FROM mastery_edges WHERE path_id = ?", (path_id,)).fetchall()
    ]
    counts: dict[str, int] = {status: 0 for status in STATUSES}
    for node in nodes:
        counts[node["status"]] = counts.get(node["status"], 0) + 1
    data = dict(row)
    data.update({
        "nodes": nodes,
        "edges": edges,
        "stats": {
            **counts,
            "total": len(nodes),
            "locked": sum(1 for node in nodes if node["locked"]),
            "verified": counts.get("verified", 0),
            "average_mastery": round(sum(node["mastery_estimate"] for node in nodes) / max(1, len(nodes)), 3),
        },
    })
    return data


def list_paths(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT p.*, (SELECT COUNT(*) FROM mastery_nodes n WHERE n.path_id = p.id) AS node_count, "
        "(SELECT COUNT(*) FROM mastery_nodes n WHERE n.path_id = p.id AND n.verified = 1) AS verified_count, "
        "(SELECT COALESCE(AVG(n.mastery_estimate), 0) FROM mastery_nodes n WHERE n.path_id = p.id) AS average_mastery "
        "FROM mastery_paths p WHERE p.project_id = ? ORDER BY p.id DESC",
        (project_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["average_mastery"] = round(float(item["average_mastery"] or 0), 3)
        result.append(item)
    return result


def _would_cycle(edges: set[tuple[int, int]], new_from: int, new_to: int) -> bool:
    """True if adding from->to closes a cycle (i.e. 'to' already reaches 'from')."""
    if new_from == new_to:
        return True
    adjacency: dict[int, list[int]] = {}
    for source, target in edges:
        adjacency.setdefault(source, []).append(target)
    stack = [new_to]
    seen: set[int] = set()
    while stack:
        current = stack.pop()
        if current == new_from:
            return True
        if current in seen:
            continue
        seen.add(current)
        stack.extend(adjacency.get(current, []))
    return False


def create_from_outline(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    title: str,
    objective: str,
    nodes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Persist a path from a validated outline. Pure Python; used by the model path and blueprints."""
    project.get_project(conn, project_id)
    cleaned: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for raw in nodes[:40]:
        name = str(raw.get("name") or "").strip()[:160]
        if not name or name.lower() in seen_names:
            continue
        seen_names.add(name.lower())
        kind = raw.get("kind") if raw.get("kind") in NODE_KINDS else "concept"
        cleaned.append({
            "name": name,
            "explanation": str(raw.get("explanation") or "")[:4000],
            "kind": kind,
            "objectives": [str(item)[:300] for item in (raw.get("objectives") or [])][:10],
            "related": [str(item)[:200] for item in (raw.get("related") or [])][:12],
            "resources": [str(item)[:300] for item in (raw.get("resources") or [])][:12],
            "diagnostic_question": str(raw.get("diagnostic_question") or "")[:1500],
            "prerequisites": [str(item) for item in (raw.get("prerequisites") or [])],
        })
    if not cleaned:
        raise ValueError("A mastery path needs at least one valid knowledge point")
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO mastery_paths(project_id, title, objective, created_at, updated_at) VALUES(?,?,?,?,?)",
        (project_id, title.strip()[:200] or "Mastery Path", objective.strip()[:3000], stamp, stamp),
    )
    path_id = int(cursor.lastrowid)
    ids_by_name: dict[str, int] = {}
    for index, node in enumerate(cleaned):
        node_cursor = conn.execute(
            "INSERT INTO mastery_nodes(path_id, project_id, name, explanation, kind, objectives, related, resources, "
            "diagnostic_question, order_index, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                path_id, project_id, node["name"], node["explanation"], node["kind"],
                json_dumps(node["objectives"]), json_dumps(node["related"]), json_dumps(node["resources"]),
                node["diagnostic_question"], index, stamp, stamp,
            ),
        )
        ids_by_name[node["name"].lower()] = int(node_cursor.lastrowid)

    accepted: set[tuple[int, int]] = set()
    for node in cleaned:
        target = ids_by_name[node["name"].lower()]
        for prerequisite in node["prerequisites"]:
            source = ids_by_name.get(str(prerequisite).strip().lower())
            if source is None or source == target or _would_cycle(accepted, source, target):
                continue
            conn.execute(
                "INSERT OR IGNORE INTO mastery_edges(path_id, from_node_id, to_node_id) VALUES(?,?,?)",
                (path_id, source, target),
            )
            accepted.add((source, target))
    conn.commit()
    return get_path(conn, path_id)


def generate_path(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    objective: str = "",
    node_limit: int = 24,
    extra_instructions: str = "",
    reasoning: str | None = None,
) -> dict[str, Any]:
    proj = project.get_project(conn, project_id)
    focus = objective.strip() or proj["objective"] or proj["description"] or proj["name"]
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=f"mastery path {focus}", limit=5)
    library_context = retrieval.context_for_prompt(conn, project_id=project_id, query=focus, limit=3, max_chars=2200)
    prompt = "\n\n".join(part for part in [
        project.snapshot_for_prompt(conn, project_id),
        memory_context,
        library_context,
        f"Design a Mastery Path for: {focus}",
        f"Use 10 to {max(10, min(node_limit, 30))} knowledge points. For each: a short name, a real explanation, "
        "kind (memory/concept/procedure/design), 2-4 objectives, related concepts, useful local resources "
        "(only if supplied above), one diagnostic question, and prerequisites by exact node name.",
        "Order nodes from foundational to advanced. Ensure the prerequisite graph is acyclic. "
        "Do not include a node whose only purpose is a book chapter title.",
        f"Extra learner instructions: {extra_instructions}" if extra_instructions else "",
        "Return JSON matching the schema.",
    ] if part)
    data = llm.chat_json(
        conn, prompt, system=MASTERY_SYSTEM, schema=MASTERY_OUTLINE_SCHEMA,
        temperature=0.5, num_predict=4000, reasoning=reasoning,
    )
    path = create_from_outline(
        conn, project_id,
        title=str(data.get("title") or proj["name"]),
        objective=str(data.get("objective") or focus),
        nodes=data.get("nodes") or [],
    )
    memory.add_memory(
        conn,
        project_id=project_id,
        layer="project",
        content=f"Mastery Path '{path['title']}' created with {len(path['nodes'])} knowledge points for: {focus[:300]}",
        importance=0.8,
        source="mastery",
        meta={"mastery_path_id": path["id"]},
    )
    return path


def _recompute_node(conn: sqlite3.Connection, node_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM mastery_nodes WHERE id = ?", (node_id,)).fetchone()
    if not row:
        raise NotFoundError("Knowledge point not found")
    evidences = conn.execute(
        "SELECT * FROM mastery_evidence WHERE node_id = ? ORDER BY created_at, id", (node_id,)
    ).fetchall()
    scores = [float(evidence["score"]) for evidence in evidences]
    status, estimate, verified = _status_from_evidence(scores, evidences)
    if row["learner_override"]:
        status = row["status"]
        verified = 0
    conn.execute(
        "UPDATE mastery_nodes SET mastery_estimate = ?, status = ?, verified = ?, updated_at = ? WHERE id = ?",
        (estimate, status, verified, now_iso(), node_id),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM mastery_nodes WHERE id = ?", (node_id,)).fetchone())


def record_evidence(
    conn: sqlite3.Connection,
    node_id: int,
    *,
    kind: str,
    score: float,
    independent: bool = False,
    source_type: str = "manual",
    source_id: int | None = None,
    note: str = "",
) -> dict[str, Any]:
    node = conn.execute("SELECT * FROM mastery_nodes WHERE id = ?", (node_id,)).fetchone()
    if not node:
        raise NotFoundError("Knowledge point not found")
    score = max(0.0, min(1.0, float(score)))
    conn.execute(
        "INSERT INTO mastery_evidence(node_id, project_id, kind, score, independent, source_type, source_id, note, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (node_id, node["project_id"], kind[:60], score, 1 if independent else 0, source_type[:60], source_id, note[:1000], now_iso()),
    )
    conn.commit()
    updated = _recompute_node(conn, node_id)
    return get_node(conn, node_id) | {"_recomputed": {"status": updated["status"], "mastery": updated["mastery_estimate"]}}


def record_review_evidence(conn: sqlite3.Connection, card_id: int, rating: int) -> None:
    """Hook from FSRS reviews: a card tagged mastery:<id> feeds the node."""
    row = conn.execute("SELECT tags, project_id FROM flashcards WHERE id = ?", (card_id,)).fetchone()
    if not row:
        return
    node_ids = []
    for tag in json_loads(row["tags"], []):
        text = str(tag)
        if text.startswith("mastery:"):
            try:
                node_ids.append(int(text.split(":", 1)[1]))
            except ValueError:
                continue
    if not node_ids:
        return
    score = {1: 0.0, 2: 0.4, 3: 0.75, 4: 0.9}.get(int(rating), 0.0)
    for node_id in node_ids:
        node = conn.execute("SELECT project_id FROM mastery_nodes WHERE id = ?", (node_id,)).fetchone()
        if not node:
            continue
        conn.execute(
            "INSERT INTO mastery_evidence(node_id, project_id, kind, score, independent, source_type, source_id, note, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (node_id, node["project_id"], "review", score, 1 if rating >= 3 else 0, "flashcard", card_id, f"FSRS rating {rating}", now_iso()),
        )
        conn.commit()
        _recompute_node(conn, node_id)


def get_node(conn: sqlite3.Connection, node_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM mastery_nodes WHERE id = ?", (node_id,)).fetchone()
    if not row:
        raise NotFoundError("Knowledge point not found")
    prerequisites = _prerequisite_map(conn, row["path_id"]).get(node_id, [])
    dependents = _dependent_map(conn, row["path_id"]).get(node_id, [])
    node = _serialize_node(row, prerequisites, dependents)
    evidence = conn.execute(
        "SELECT * FROM mastery_evidence WHERE node_id = ? ORDER BY created_at DESC, id DESC LIMIT 100", (node_id,)
    ).fetchall()
    node["evidence"] = [dict(item) for item in evidence]
    node["cards"] = [
        dict(card) for card in conn.execute(
            "SELECT id, front, back, due, state, tags FROM flashcards WHERE project_id = ? AND tags LIKE ? "
            "ORDER BY id DESC LIMIT 30",
            (row["project_id"], f'%mastery:{node_id}%'),
        ).fetchall()
    ]
    node["questions"] = [
        dict(question) for question in conn.execute(
            "SELECT id, question, question_type, difficulty, review_status FROM questions "
            "WHERE project_id = ? AND topic = ? ORDER BY id DESC LIMIT 20",
            (row["project_id"], row["name"]),
        ).fetchall()
    ]
    return node


def update_node(conn: sqlite3.Connection, node_id: int, fields: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM mastery_nodes WHERE id = ?", (node_id,)).fetchone()
    if not row:
        raise NotFoundError("Knowledge point not found")
    allowed = {"name", "explanation", "kind", "objectives", "related", "resources", "diagnostic_question", "learner_override", "status"}
    updates: dict[str, Any] = {}
    for key, value in fields.items():
        if key not in allowed or value is None:
            continue
        if key in {"objectives", "related", "resources"}:
            updates[key] = json_dumps([str(item) for item in value][:20])
        elif key == "kind":
            if value in NODE_KINDS:
                updates[key] = value
        elif key == "status":
            if value in STATUSES:
                updates[key] = value
        elif key == "learner_override":
            updates[key] = 1 if value else 0
        else:
            updates[key] = str(value)[:4000]
    if updates:
        updates["updated_at"] = now_iso()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        conn.execute(f"UPDATE mastery_nodes SET {assignments} WHERE id = ?", [*updates.values(), node_id])
        conn.commit()
        if "learner_override" in updates or "status" in updates:
            _recompute_node(conn, node_id)
    return get_node(conn, node_id)


def set_prerequisites(conn: sqlite3.Connection, node_id: int, prerequisite_ids: list[int]) -> dict[str, Any]:
    node = conn.execute("SELECT * FROM mastery_nodes WHERE id = ?", (node_id,)).fetchone()
    if not node:
        raise NotFoundError("Knowledge point not found")
    path_id = node["path_id"]
    existing = {
        (row["from_node_id"], row["to_node_id"])
        for row in conn.execute("SELECT from_node_id, to_node_id FROM mastery_edges WHERE path_id = ?", (path_id,)).fetchall()
    }
    others = {edge for edge in existing if edge[1] != node_id}
    accepted = set(others)
    valid = [
        int(item) for item in prerequisite_ids
        if int(item) != node_id
        and conn.execute("SELECT 1 FROM mastery_nodes WHERE id = ? AND path_id = ?", (int(item), path_id)).fetchone()
    ]
    for source in valid:
        if not _would_cycle(accepted, source, node_id):
            accepted.add((source, node_id))
    conn.execute("DELETE FROM mastery_edges WHERE to_node_id = ?", (node_id,))
    for source, target in accepted:
        conn.execute("INSERT OR IGNORE INTO mastery_edges(path_id, from_node_id, to_node_id) VALUES(?,?,?)", (path_id, source, target))
    conn.commit()
    return get_node(conn, node_id)


def add_node(conn: sqlite3.Connection, path_id: int, *, name: str, explanation: str = "", kind: str = "concept") -> dict[str, Any]:
    path = conn.execute("SELECT * FROM mastery_paths WHERE id = ?", (path_id,)).fetchone()
    if not path:
        raise NotFoundError("Mastery path not found")
    order = conn.execute("SELECT COALESCE(MAX(order_index), -1) + 1 FROM mastery_nodes WHERE path_id = ?", (path_id,)).fetchone()[0]
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO mastery_nodes(path_id, project_id, name, explanation, kind, order_index, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (path_id, path["project_id"], name.strip()[:160] or "Untitled point", explanation[:4000], kind if kind in NODE_KINDS else "concept", order, stamp, stamp),
    )
    conn.commit()
    return get_node(conn, int(cursor.lastrowid))


def delete_node(conn: sqlite3.Connection, node_id: int) -> bool:
    cursor = conn.execute("DELETE FROM mastery_nodes WHERE id = ?", (node_id,))
    conn.commit()
    return cursor.rowcount > 0


def update_path(conn: sqlite3.Connection, path_id: int, fields: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM mastery_paths WHERE id = ?", (path_id,)).fetchone()
    if not row:
        raise NotFoundError("Mastery path not found")
    updates = {key: str(value)[:3000] for key, value in fields.items() if key in {"title", "objective", "status"} and value is not None}
    if updates:
        updates["updated_at"] = now_iso()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        conn.execute(f"UPDATE mastery_paths SET {assignments} WHERE id = ?", [*updates.values(), path_id])
        conn.commit()
    return get_path(conn, path_id)


def delete_path(conn: sqlite3.Connection, path_id: int) -> bool:
    cursor = conn.execute("DELETE FROM mastery_paths WHERE id = ?", (path_id,))
    conn.commit()
    return cursor.rowcount > 0


__all__ = [
    "MASTERY_OUTLINE_SCHEMA", "NODE_KINDS", "STATUSES", "add_node", "compute_mastery",
    "create_from_outline", "delete_node", "delete_path", "generate_path", "get_node",
    "get_path", "list_paths", "record_evidence", "record_review_evidence", "set_prerequisites",
    "update_node", "update_path",
]
