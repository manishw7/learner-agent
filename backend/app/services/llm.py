"""LLM-facing orchestration: structured JSON generation and the bounded tool loop.

Python owns validation, execution and persistence. The model may only request
tools that are registered and model-exposed.
"""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from ..db import get_setting
from . import ollama
from .ollama import OllamaError


class LLMError(RuntimeError):
    """The local model produced unusable output."""


def _strip_fences(text: str) -> str:
    text = text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if match:
        return match.group(1).strip()
    return text


def parse_json(text: str) -> dict[str, Any]:
    cleaned = _strip_fences(text)
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
        raise LLMError("Expected a JSON object")
    except json.JSONDecodeError:
        pass
    # Recover the first balanced object from noisy output.
    start = cleaned.find("{")
    if start >= 0:
        depth = 0
        in_string = False
        escape = False
        for index in range(start, len(cleaned)):
            char = cleaned[index]
            if in_string:
                if escape:
                    escape = False
                elif char == "\\":
                    escape = True
                elif char == '"':
                    in_string = False
            elif char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    candidate = cleaned[start : index + 1]
                    try:
                        value = json.loads(candidate)
                        if isinstance(value, dict):
                            return value
                    except json.JSONDecodeError:
                        break
    raise LLMError(f"Model did not return valid JSON: {cleaned[:300]}")


def chat_json(
    conn: sqlite3.Connection,
    prompt: str,
    *,
    system: str | None = None,
    schema: dict[str, Any] | None = None,
    temperature: float | None = 0.3,
    num_predict: int | None = 1800,
) -> dict[str, Any]:
    messages: list[dict[str, Any]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = ollama.chat(
        conn,
        messages,
        format=schema if schema is not None else "json",
        temperature=temperature,
        num_predict=num_predict,
    )
    try:
        return parse_json(response["content"])
    except LLMError:
        if response.get("done_reason") == "length":
            raise LLMError(
                "The local model ran out of output space before finishing valid JSON. "
                "Try a smaller request, or raise the context/output budget in Settings."
            ) from None
        raise


def agent_loop(
    conn: sqlite3.Connection,
    *,
    project_id: int | None,
    system: str,
    history: list[dict[str, Any]],
    registry: Any,
    max_iterations: int | None = None,
) -> dict[str, Any]:
    """Run a bounded tool-calling loop and return the final assistant message.

    Every tool result (including errors) is fed back to the model explicitly.
    """
    if max_iterations is None:
        max_iterations = int(get_setting(conn, "max_tool_iterations", "4") or 4)
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}, *history]
    tool_specs = registry.ollama_specs()
    executed: list[dict[str, Any]] = []

    for _ in range(max(1, max_iterations)):
        response = ollama.chat(conn, messages, tools=tool_specs or None, num_predict=1800)
        calls = response.get("tool_calls") or []
        content = (response.get("content") or "").strip()
        if not calls:
            return {"content": content, "tool_calls": executed}
        assistant_message: dict[str, Any] = {"role": "assistant", "content": content, "tool_calls": calls}
        messages.append(assistant_message)
        for call in calls:
            function = call.get("function") or {}
            name = function.get("name") or ""
            raw_args = function.get("arguments") or {}
            result = registry.execute(name, raw_args, conn=conn, project_id=project_id)
            executed.append({"name": name, "arguments": raw_args, "result": result})
            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": json.dumps(result, ensure_ascii=False)[:6000],
            })

    # Tool budget exhausted: ask once more for a final answer without tools.
    final = ollama.chat(conn, messages + [{
        "role": "user",
        "content": "You have reached the tool-call limit. Answer now using what you have, and say what is still unknown.",
    }])
    return {"content": (final.get("content") or "").strip(), "tool_calls": executed}


def truncate(text: str, limit: int) -> str:
    text = text or ""
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


__all__ = ["LLMError", "OllamaError", "agent_loop", "chat_json", "parse_json", "truncate"]
