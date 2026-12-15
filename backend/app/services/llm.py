"""LLM-facing orchestration: structured JSON generation and the bounded tool loop.

Python owns validation, execution and persistence. The model may only request
tools that are registered and model-exposed.
"""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, Iterator

from ..db import get_setting
from . import ollama
from .ollama import OllamaError


class LLMError(RuntimeError):
    """The local model produced unusable output."""


EMPTY_ANSWER_FALLBACK = (
    "The local model returned no visible answer (it may have spent the whole output budget on hidden "
    "reasoning). Switch to Fast mode or raise the context budget, then try again."
)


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


def _reasoning_flag(reasoning: str | None) -> bool | None:
    if reasoning == "deep":
        return True
    if reasoning == "fast":
        return False
    return None


def chat_json(
    conn: sqlite3.Connection,
    prompt: str,
    *,
    system: str | None = None,
    schema: dict[str, Any] | None = None,
    temperature: float | None = 0.3,
    num_predict: int | None = 1800,
    reasoning: str | None = None,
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
        think=_reasoning_flag(reasoning),
    )
    try:
        return parse_json(response["content"])
    except LLMError:
        if not (response.get("content") or "").strip():
            raise LLMError(EMPTY_ANSWER_FALLBACK) from None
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
    reasoning: str | None = None,
) -> dict[str, Any]:
    """Run a bounded tool-calling loop and return the final assistant message.

    Every tool result (including errors) is fed back to the model explicitly.
    """
    if max_iterations is None:
        max_iterations = int(get_setting(conn, "max_tool_iterations", "4") or 4)
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}, *history]
    tool_specs = registry.ollama_specs()
    executed: list[dict[str, Any]] = []
    cache: dict[str, dict[str, Any]] = {}

    for _ in range(max(1, max_iterations)):
        response = ollama.chat(
            conn, messages, tools=tool_specs or None, num_predict=1800, think=_reasoning_flag(reasoning)
        )
        calls = response.get("tool_calls") or []
        content = (response.get("content") or "").strip()
        if not calls and not content:
            content = EMPTY_ANSWER_FALLBACK
        if not calls:
            return {"content": content, "tool_calls": executed}
        assistant_message: dict[str, Any] = {"role": "assistant", "content": content, "tool_calls": calls}
        messages.append(assistant_message)
        for call in calls:
            function = call.get("function") or {}
            name = function.get("name") or ""
            raw_args = function.get("arguments") or {}
            key = name + json.dumps(raw_args, sort_keys=True, default=str)
            duplicate = key in cache
            if duplicate:
                result = cache[key]
            else:
                result = registry.execute(name, raw_args, conn=conn, project_id=project_id)
                cache[key] = result
            executed.append({"name": name, "arguments": raw_args, "result": result})
            tool_payload = {**result, "_duplicate_call_served_from_cache": True} if duplicate else result
            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": json.dumps(tool_payload, ensure_ascii=False)[:6000],
            })

    # Tool budget exhausted: ask once more for a final answer without tools.
    final = ollama.chat(conn, messages + [{
        "role": "user",
        "content": "You have reached the tool-call limit. Answer now using what you have, and say what is still unknown.",
    }], think=_reasoning_flag(reasoning))
    return {"content": (final.get("content") or "").strip(), "tool_calls": executed}


def truncate(text: str, limit: int) -> str:
    text = text or ""
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _summarize_result(result: dict[str, Any], limit: int = 400) -> str:
    try:
        text = json.dumps(result, ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(result)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def agent_stream(
    conn: sqlite3.Connection,
    *,
    project_id: int | None,
    system: str,
    history: list[dict[str, Any]],
    registry: Any,
    max_iterations: int | None = None,
    reasoning: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream a teaching turn as structured events.

    Events: token, tool_start, tool_result, done. Duplicate tool calls in one
    turn are served from a cache instead of being executed twice.
    """
    if max_iterations is None:
        max_iterations = int(get_setting(conn, "max_tool_iterations", "4") or 4)
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}, *history]
    tool_specs = registry.ollama_specs()
    executed: list[dict[str, Any]] = []
    cache: dict[str, dict[str, Any]] = {}
    think = _reasoning_flag(reasoning)
    visible_parts: list[str] = []

    for _ in range(max(1, max_iterations)):
        content_parts: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        for chunk in ollama.chat_stream(
            conn, messages, tools=tool_specs or None, num_predict=1800, think=think
        ):
            if chunk["content"]:
                content_parts.append(chunk["content"])
                visible_parts.append(chunk["content"])
                yield {"type": "token", "text": chunk["content"]}
            if chunk["tool_calls"]:
                tool_calls.extend(chunk["tool_calls"])
        content = "".join(content_parts)
        if not tool_calls:
            if not content.strip():
                visible_parts.append(EMPTY_ANSWER_FALLBACK)
                yield {"type": "token", "text": EMPTY_ANSWER_FALLBACK}
            yield {"type": "done", "content": "".join(visible_parts), "tool_calls": executed}
            return
        messages.append({"role": "assistant", "content": content, "tool_calls": tool_calls})
        for call in tool_calls:
            function = call.get("function") or {}
            name = function.get("name") or ""
            raw_args = function.get("arguments") or {}
            yield {"type": "tool_start", "name": name, "arguments": raw_args}
            key = name + json.dumps(raw_args, sort_keys=True, default=str)
            duplicate = key in cache
            if duplicate:
                result = cache[key]
            else:
                result = registry.execute(name, raw_args, conn=conn, project_id=project_id)
                cache[key] = result
            executed.append({"name": name, "arguments": raw_args, "result": result})
            yield {
                "type": "tool_result",
                "name": name,
                "ok": bool(result.get("ok", True)),
                "summary": _summarize_result(result),
                "duplicate": duplicate,
            }
            tool_payload = {**result, "_duplicate_call_served_from_cache": True} if duplicate else result
            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": json.dumps(tool_payload, ensure_ascii=False)[:6000],
            })

    messages.append({
        "role": "user",
        "content": "You have reached the tool-call limit. Answer now using what you have, and say what is still unknown.",
    })
    final_parts: list[str] = []
    for chunk in ollama.chat_stream(conn, messages, num_predict=1800, think=think):
        if chunk["content"]:
            final_parts.append(chunk["content"])
            visible_parts.append(chunk["content"])
            yield {"type": "token", "text": chunk["content"]}
    yield {"type": "done", "content": "".join(visible_parts), "tool_calls": executed}


__all__ = [
    "LLMError", "OllamaError", "agent_loop", "agent_stream", "chat_json", "parse_json", "truncate",
]
