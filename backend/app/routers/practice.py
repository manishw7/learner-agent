"""Practice centre: exercise generation, submission and sandboxed code."""
from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter

from ..deps import Db
from ..services import practice, sandbox

router = APIRouter(prefix="/api", tags=["practice"])


class ExerciseCreate(BaseModel):
    kind: str = "quiz"
    difficulty: str = "medium"
    topic: str = Field("", max_length=500)
    module_id: int | None = None


class AttemptCreate(BaseModel):
    answer: str = Field(..., min_length=1, max_length=20_000)
    hint_level: int = Field(0, ge=0, le=4)


class ComputeRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=12_000)
    tests: str | None = Field(None, max_length=6000)


@router.get("/practice/kinds")
def kinds() -> dict:
    return {"kinds": [{"id": key, **value} for key, value in practice.KINDS.items()]}


@router.get("/assessments")
def assessments() -> dict:
    from ..services import assessments as assessment_registry

    return {"assessments": assessment_registry.public_specs()}


@router.get("/projects/{project_id}/exercises")
def list_exercises(conn: Db, project_id: int) -> dict:
    return {"exercises": practice.list_exercises(conn, project_id)}


@router.post("/projects/{project_id}/exercises", status_code=201)
def generate_exercise(conn: Db, project_id: int, payload: ExerciseCreate) -> dict:
    return {"exercise": practice.generate_exercise(
        conn, project_id, kind=payload.kind, difficulty=payload.difficulty,
        topic=payload.topic, module_id=payload.module_id,
    )}


@router.get("/exercises/{exercise_id}")
def get_exercise(conn: Db, exercise_id: int, include_solution: bool = False) -> dict:
    return {"exercise": practice.get_exercise(conn, exercise_id, include_solution=include_solution)}


@router.post("/exercises/{exercise_id}/attempts", status_code=201)
def submit_attempt(conn: Db, exercise_id: int, payload: AttemptCreate) -> dict:
    return practice.submit_attempt(conn, exercise_id, answer=payload.answer, hint_level=payload.hint_level)


@router.get("/projects/{project_id}/attempts")
def attempts(conn: Db, project_id: int) -> dict:
    return {"attempts": practice.attempt_history(conn, project_id)}


@router.post("/projects/{project_id}/compute")
def run_code(conn: Db, project_id: int, payload: ComputeRequest) -> dict:
    # project_id is validated for scoping/logging; the sandbox itself is isolated.
    from ..services import project

    project.get_project(conn, project_id)
    return sandbox.run_python(payload.code, payload.tests)
