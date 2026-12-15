"""Simulation endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter

from ..deps import Db
from ..services import simulations

router = APIRouter(prefix="/api", tags=["simulations"])


class SimulationCreate(BaseModel):
    topic: str = Field("", max_length=500)
    difficulty: str = "medium"


class AttemptCreate(BaseModel):
    prediction: str = Field(..., min_length=1, max_length=5000)
    expected_outcome: str = Field("", max_length=3000)
    risks: str = Field("", max_length=3000)
    missing_info: str = Field("", max_length=3000)


@router.get("/projects/{project_id}/simulations")
def list_simulations(conn: Db, project_id: int) -> dict:
    return {"simulations": simulations.list_simulations(conn, project_id)}


@router.post("/projects/{project_id}/simulations", status_code=201)
def create_simulation(conn: Db, project_id: int, payload: SimulationCreate) -> dict:
    return {"simulation": simulations.generate_simulation(
        conn, project_id, topic=payload.topic, difficulty=payload.difficulty
    )}


@router.get("/simulations/{simulation_id}")
def get_simulation(conn: Db, simulation_id: int) -> dict:
    return {"simulation": simulations.get_simulation(conn, simulation_id)}


@router.post("/simulations/{simulation_id}/attempts", status_code=201)
def attempt(conn: Db, simulation_id: int, payload: AttemptCreate) -> dict:
    return simulations.attempt_simulation(
        conn, simulation_id,
        prediction=payload.prediction,
        expected_outcome=payload.expected_outcome,
        risks=payload.risks,
        missing_info=payload.missing_info,
    )


@router.get("/projects/{project_id}/simulation-attempts")
def attempts(conn: Db, project_id: int) -> dict:
    return {"attempts": simulations.list_attempts(conn, project_id)}
