"""Capability catalog, execution and run history."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..deps import Db
from ..services import capabilities

router = APIRouter(prefix="/api", tags=["capabilities"])


@router.get("/capabilities")
def list_capabilities() -> dict:
    return {"capabilities": capabilities.default_capabilities().catalog()}


@router.post("/projects/{project_id}/capabilities/{name}/run", status_code=201)
def run_capability(conn: Db, project_id: int, name: str, payload: dict | None = None) -> dict:
    registry = capabilities.default_capabilities()
    if not registry.get(name):
        raise HTTPException(status_code=404, detail=f"Unknown capability: {name}")
    return registry.run(conn, project_id, name, payload or {})


@router.get("/projects/{project_id}/capability-runs")
def list_runs(conn: Db, project_id: int) -> dict:
    return {"runs": capabilities.list_runs(conn, project_id)}


@router.get("/capability-runs/{run_id}")
def get_run(conn: Db, run_id: int) -> dict:
    return {"run": capabilities.get_run(conn, run_id)}


@router.post("/exam-runs/{run_id}/submit")
def submit_exam(conn: Db, run_id: int, payload: dict) -> dict:
    answers = payload.get("answers") or []
    return {"exam": capabilities.submit_exam(conn, run_id, answers)}
