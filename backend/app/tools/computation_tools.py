"""Computation tools: exact arithmetic executed by Python, not the model."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..services import computation
from .registry import ToolContext, ToolRegistry, ToolSpec


class CalculateArgs(BaseModel):
    expression: str = Field(..., min_length=1, max_length=500, description="Arithmetic expression, e.g. (3+4)*2 or sqrt(2)")


class VerifyArgs(BaseModel):
    expression: str = Field(..., min_length=1, max_length=500)
    learner_answer: str = Field(..., max_length=2000)
    tolerance: float = Field(0.01, gt=0, le=10)


def calculate(ctx: ToolContext, args: CalculateArgs) -> dict:
    result = computation.calculate(args.expression)
    return {"ok": True, **result}


def verify(ctx: ToolContext, args: VerifyArgs) -> dict:
    computed = computation.calculate(args.expression)
    check = computation.check_numeric(args.learner_answer, float(computed["value"]), args.tolerance)
    return {"ok": True, "expression": args.expression, "computed": computed["value"], "check": check}


def register(registry: ToolRegistry) -> None:
    registry.register(ToolSpec(
        name="calculate",
        description="Evaluate an arithmetic expression exactly in Python.",
        input_model=CalculateArgs,
        handler=calculate,
    ))
    registry.register(ToolSpec(
        name="verify_numeric_answer",
        description="Compute an expression and check the learner's numeric answer against it.",
        input_model=VerifyArgs,
        handler=verify,
    ))
