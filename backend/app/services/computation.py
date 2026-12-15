"""Safe arithmetic evaluation and numeric answer checking.

Only numeric literals, arithmetic operators and a whitelist of math functions
are accepted. No names, attributes, calls to arbitrary objects or code execution.
"""
from __future__ import annotations

import ast
import math
import re
from typing import Any

FUNCTIONS = {
    "abs": abs, "round": round, "min": min, "max": max,
    "sqrt": math.sqrt, "exp": math.exp, "log": math.log, "log10": math.log10,
    "sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin,
    "acos": math.acos, "atan": math.atan, "floor": math.floor, "ceil": math.ceil,
    "factorial": math.factorial, "gcd": math.gcd,
}
CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau}
MAX_NODES = 300
MAX_EXPONENT = 1000
NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")


class CalculationError(ValueError):
    pass


def calculate(expression: str) -> dict[str, Any]:
    expression = (expression or "").strip()
    if not expression or len(expression) > 500:
        raise CalculationError("Expression is empty or too long")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise CalculationError(f"Invalid expression: {exc.msg}") from exc
    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_NODES:
        raise CalculationError("Expression is too complex")
    value = _eval(tree.body)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CalculationError("Expression did not produce a number")
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise CalculationError("Result is not a finite number")
    return {"expression": expression, "value": value}


def _eval(node: ast.AST) -> Any:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise CalculationError("Only numeric literals are allowed")
    if isinstance(node, ast.BinOp):
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.FloorDiv):
            return left // right
        if isinstance(node.op, ast.Mod):
            return left % right
        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_EXPONENT:
                raise CalculationError("Exponent is too large")
            if isinstance(left, int) and right > 0 and left.bit_length() * right > 100_000:
                raise CalculationError("Result would be too large")
            return left ** right
        raise CalculationError("Unsupported operator")
    if isinstance(node, ast.UnaryOp):
        operand = _eval(node.operand)
        if isinstance(node.op, ast.UAdd):
            return +operand
        if isinstance(node.op, ast.USub):
            return -operand
        raise CalculationError("Unsupported unary operator")
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
            raise CalculationError("Function is not allowed")
        if node.keywords:
            raise CalculationError("Keyword arguments are not allowed")
        args = [_eval(arg) for arg in node.args]
        return FUNCTIONS[node.func.id](*args)
    if isinstance(node, ast.Name):
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        raise CalculationError(f"Unknown name: {node.id}")
    raise CalculationError(f"Unsupported syntax: {type(node).__name__}")


def extract_number(text: str) -> float | None:
    matches = NUMBER_RE.findall(text or "")
    if not matches:
        return None
    try:
        return float(matches[-1])
    except ValueError:
        return None


def check_numeric(answer: str, expected: float, tolerance: float = 0.01) -> dict[str, Any]:
    found = extract_number(answer)
    if found is None:
        return {"checked": True, "correct": False, "reason": "No numeric answer found", "expected": expected}
    correct = abs(found - expected) <= max(tolerance, abs(expected) * 1e-6)
    return {
        "checked": True,
        "correct": correct,
        "expected": expected,
        "found": found,
        "tolerance": tolerance,
        "reason": "Answer matches within tolerance" if correct else "Numeric answer does not match",
    }
