"""Mastery Path endpoints: graph, evidence, node workspace actions."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from ..deps import Db
from ..db import json_loads, now_iso
from ..services import flashcards, mastery, practice, teaching

router = APIRouter(prefix="/api", tags=["mastery"])


class GenerateRequest(BaseModel):
    objective: str = Field("", max_length=3000)
    node_limit: int = Field(24, ge=5, le=40)
    extra_instructions: str = Field("", max_length=2000)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class PathUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    objective: str | None = Field(None, max_length=3000)
    status: str | None = None


class NodeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    explanation: str = Field("", max_length=4000)
    kind: str = "concept"


class NodeUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=160)
    explanation: str | None = Field(None, max_length=4000)
    kind: str | None = None
    objectives: list[str] | None = None
    related: list[str] | None = None
    resources: list[str] | None = None
    diagnostic_question: str | None = Field(None, max_length=1500)
    learner_override: bool | None = None
    status: str | None = None


class PrerequisiteUpdate(BaseModel):
    prerequisite_ids: list[int] = Field(default_factory=list, max_length=40)


class EvidenceCreate(BaseModel):
    kind: str = Field(..., min_length=2, max_length=60)
    score: float = Field(..., ge=0, le=1)
    independent: bool = False
    source_type: str = Field("manual", max_length=60)
    source_id: int | None = None
    note: str = Field("", max_length=1000)


class NodePractice(BaseModel):
    kind: str = "quiz"
    difficulty: str = "medium"


class NodeCards(BaseModel):
    count: int = Field(3, ge=1, le=5)


@router.get("/projects/{project_id}/mastery-paths")
def list_paths(conn: Db, project_id: int) -> dict:
    return {"paths": mastery.list_paths(conn, project_id)}


@router.post("/projects/{project_id}/mastery-paths/generate", status_code=201)
def generate(conn: Db, project_id: int, payload: GenerateRequest) -> dict:
    return {"path": mastery.generate_path(
        conn, project_id,
        objective=payload.objective,
        node_limit=payload.node_limit,
        extra_instructions=payload.extra_instructions,
        reasoning=payload.reasoning_mode,
    )}


@router.get("/mastery-paths/{path_id}")
def get_path(conn: Db, path_id: int) -> dict:
    return {"path": mastery.get_path(conn, path_id)}


@router.patch("/mastery-paths/{path_id}")
def update_path(conn: Db, path_id: int, payload: PathUpdate) -> dict:
    return {"path": mastery.update_path(conn, path_id, payload.model_dump(exclude_unset=True))}


@router.delete("/mastery-paths/{path_id}")
def delete_path(conn: Db, path_id: int, confirm: bool = False) -> dict:
    if not confirm:
        raise HTTPException(status_code=400, detail="Deleting a path erases its graph and evidence. Pass confirm=true.")
    return {"deleted": mastery.delete_path(conn, path_id)}


@router.post("/mastery-paths/{path_id}/nodes", status_code=201)
def create_node(conn: Db, path_id: int, payload: NodeCreate) -> dict:
    return {"node": mastery.add_node(conn, path_id, name=payload.name, explanation=payload.explanation, kind=payload.kind)}


@router.get("/mastery-nodes/{node_id}")
def get_node(conn: Db, node_id: int) -> dict:
    return {"node": mastery.get_node(conn, node_id)}


@router.patch("/mastery-nodes/{node_id}")
def update_node(conn: Db, node_id: int, payload: NodeUpdate) -> dict:
    return {"node": mastery.update_node(conn, node_id, payload.model_dump(exclude_unset=True))}


@router.delete("/mastery-nodes/{node_id}")
def delete_node(conn: Db, node_id: int, confirm: bool = False) -> dict:
    if not confirm:
        raise HTTPException(status_code=400, detail="Pass confirm=true to delete this knowledge point.")
    return {"deleted": mastery.delete_node(conn, node_id)}


@router.put("/mastery-nodes/{node_id}/prerequisites")
def set_prerequisites(conn: Db, node_id: int, payload: PrerequisiteUpdate) -> dict:
    return {"node": mastery.set_prerequisites(conn, node_id, payload.prerequisite_ids)}


@router.post("/mastery-nodes/{node_id}/evidence", status_code=201)
def add_evidence(conn: Db, node_id: int, payload: EvidenceCreate) -> dict:
    return {"node": mastery.record_evidence(
        conn, node_id, kind=payload.kind, score=payload.score, independent=payload.independent,
        source_type=payload.source_type, source_id=payload.source_id, note=payload.note,
    )}


@router.post("/mastery-nodes/{node_id}/practice", status_code=201)
def node_practice(conn: Db, node_id: int, payload: NodePractice) -> dict:
    node = mastery.get_node(conn, node_id)
    exercise = practice.generate_exercise(
        conn, node["project_id"], kind=payload.kind, difficulty=payload.difficulty,
        topic=f"{node['name']}: {node['explanation'][:300]}", mastery_node_id=node_id,
    )
    return {"exercise": exercise}


@router.post("/mastery-nodes/{node_id}/review-cards", status_code=201)
def node_cards(conn: Db, node_id: int, payload: NodeCards) -> dict:
    node = mastery.get_node(conn, node_id)
    cards = practice.generate_flashcards(
        conn, project_id=node["project_id"],
        topic=f"{node['name']}: {node['explanation'][:400]}",
        count=payload.count, extra_tags=[f"mastery:{node_id}"],
    )
    return {"cards": cards}


@router.post("/mastery-nodes/{node_id}/diagnostic-session", status_code=201)
def diagnostic_session(conn: Db, node_id: int) -> dict:
    node = mastery.get_node(conn, node_id)
    session = teaching.create_session(
        conn, node["project_id"], mode="socratic",
        title=f"Mastery check: {node['name']}",
        context={"mastery_node_id": node_id, "section": "diagnostic"},
    )
    question = node["diagnostic_question"] or (
        f"Explain '{node['name']}' in your own words, then give one concrete example of where it is used."
    )
    conn.execute(
        "INSERT INTO messages(session_id, project_id, role, content, meta, created_at) VALUES(?,?,?,?,?,?)",
        (session["id"], node["project_id"], "assistant", question, "{}", now_iso()),
    )
    conn.commit()
    return {"session": teaching.get_session(conn, session["id"])}
