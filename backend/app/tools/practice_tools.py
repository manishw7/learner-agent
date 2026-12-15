"""Practice tools: deterministic answer checking, card creation, sandboxed code."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..services import computation, diagnostic, practice, sandbox
from .registry import ToolContext, ToolRegistry, ToolSpec


class EvaluateArgs(BaseModel):
    expected_answer: str = Field(..., min_length=1, max_length=4000)
    learner_answer: str = Field(..., max_length=8000)
    tolerance: float = Field(0.01, gt=0, le=10)


class FlashcardArgs(BaseModel):
    topic: str = Field(..., min_length=2, max_length=300)
    count: int = Field(3, ge=1, le=5)


class RunPythonArgs(BaseModel):
    code: str = Field(..., min_length=1, max_length=12000, description="Python code to execute in the sandbox")
    tests: str | None = Field(None, max_length=6000, description="Optional assert-based checks appended after the code")


def evaluate(ctx: ToolContext, args: EvaluateArgs) -> dict:
    sim = diagnostic.similarity(args.expected_answer, args.learner_answer)
    numeric_expected = computation.extract_number(args.expected_answer)
    numeric = None
    if numeric_expected is not None:
        numeric = computation.check_numeric(args.learner_answer, numeric_expected, args.tolerance)
    return {
        "ok": True,
        "text_similarity": sim,
        "numeric_check": numeric,
        "note": "Deterministic check only. Use it to guide feedback, not as a final grade for open-ended answers.",
    }


def make_flashcards(ctx: ToolContext, args: FlashcardArgs) -> dict:
    if ctx.project_id is None:
        return {"ok": False, "error": "No project is selected"}
    cards = practice.generate_flashcards(ctx.conn, project_id=ctx.project_id, topic=args.topic, count=args.count)
    return {"ok": True, "cards": [{"id": card["id"], "front": card["front"]} for card in cards]}


def run_python(ctx: ToolContext, args: RunPythonArgs) -> dict:
    if sandbox.isolation_mode() != "seatbelt":
        return {
            "ok": False,
            "error": "Model-generated code execution is disabled: OS-level sandboxing is not available on this platform.",
            "isolation": sandbox.isolation_mode(),
        }
    result = sandbox.run_python(args.code, args.tests)
    return {"ok": result["ok"], **{key: result[key] for key in (
        "stdout", "stderr", "exit_code", "timed_out", "duration_ms", "network_isolated",
        "filesystem_isolated", "isolation",
    )}}


def register(registry: ToolRegistry) -> None:
    registry.register(ToolSpec(
        name="evaluate_answer",
        description="Deterministically compare a learner answer with an expected answer (text overlap and numeric check).",
        input_model=EvaluateArgs,
        handler=evaluate,
    ))
    registry.register(ToolSpec(
        name="generate_flashcards",
        description="Create spaced-repetition cards about a topic and add them to this project's review queue.",
        input_model=FlashcardArgs,
        handler=make_flashcards,
        permission="write",
    ))
    registry.register(ToolSpec(
        name="run_python",
        description="Run short Python code in the local sandbox to check an exercise. No network, limited time and memory.",
        input_model=RunPythonArgs,
        handler=run_python,
        permission="execute",
    ))
