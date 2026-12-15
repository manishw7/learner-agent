"""Thin, synchronous client for the local Ollama server.

Only 127.0.0.1 is ever contacted. There is no cloud fallback anywhere in the
codebase: if Ollama is unavailable the caller gets an explicit error.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Iterator

import httpx

from .. import config
from ..db import get_setting


class OllamaError(RuntimeError):
    """Base error for local model calls."""


class OllamaUnavailable(OllamaError):
    """The Ollama server cannot be reached."""


def base_url(conn: sqlite3.Connection | None = None) -> str:
    if conn is not None:
        return get_setting(conn, "ollama_url", config.DEFAULT_OLLAMA_URL) or config.DEFAULT_OLLAMA_URL
    return config.DEFAULT_OLLAMA_URL


def chat_model(conn: sqlite3.Connection) -> str:
    return get_setting(conn, "chat_model", config.DEFAULT_CHAT_MODEL) or config.DEFAULT_CHAT_MODEL


def embedding_model(conn: sqlite3.Connection) -> str:
    return get_setting(conn, "embedding_model", config.DEFAULT_EMBED_MODEL) or config.DEFAULT_EMBED_MODEL


def _timeout(seconds: float = 300) -> httpx.Timeout:
    return httpx.Timeout(connect=5.0, read=seconds, write=30.0, pool=10.0)


def list_models(url: str | None = None) -> list[dict[str, Any]]:
    try:
        with httpx.Client(timeout=_timeout(10)) as client:
            response = client.get(f"{url or config.DEFAULT_OLLAMA_URL}/api/tags")
            response.raise_for_status()
            return response.json().get("models", [])
    except (httpx.HTTPError, ValueError) as exc:
        raise OllamaUnavailable(f"Ollama is not reachable: {exc}") from exc


def status(conn: sqlite3.Connection) -> dict[str, Any]:
    url = base_url(conn)
    chat = chat_model(conn)
    embed = embedding_model(conn)
    result: dict[str, Any] = {
        "url": url,
        "reachable": False,
        "models": [],
        "chat_model": chat,
        "embedding_model": embed,
        "chat_model_available": False,
        "embedding_model_available": False,
        "error": None,
    }
    try:
        models = list_models(url)
    except OllamaUnavailable as exc:
        result["error"] = str(exc)
        return result
    result["reachable"] = True
    result["models"] = [
        {"name": m.get("name"), "size": m.get("size"), "modified_at": m.get("modified_at")}
        for m in models
    ]
    names = {m.get("name", "").split(":")[0] for m in models}
    result["chat_model_available"] = chat.split(":")[0] in names
    result["embedding_model_available"] = embed.split(":")[0] in names
    return result


def _resolve_think(conn: sqlite3.Connection, think: bool | None) -> bool:
    if think is None:
        return (get_setting(conn, "reasoning_mode", "fast") or "fast") == "deep"
    return bool(think)


def _chat_payload(
    conn: sqlite3.Connection,
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None,
    format: dict[str, Any] | str | None,
    model: str | None,
    temperature: float | None,
    num_ctx: int | None,
    num_predict: int | None,
    think: bool | None,
    stream: bool,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model or chat_model(conn),
        "messages": messages,
        "stream": stream,
        "options": {},
    }
    if tools:
        payload["tools"] = tools
    if format is not None:
        payload["format"] = format
    if temperature is None:
        temperature = float(get_setting(conn, "temperature", "0.6") or 0.6)
    payload["options"]["temperature"] = temperature
    ctx = num_ctx or int(get_setting(conn, "context_window", str(config.DEFAULT_CONTEXT_WINDOW)) or 8192)
    payload["options"]["num_ctx"] = ctx
    if num_predict:
        payload["options"]["num_predict"] = num_predict
    # Two explicit reasoning modes. Fast disables Qwen's hidden thinking for
    # latency; deep enables it for hard reasoning. Hidden reasoning counts
    # against num_predict, so deep gets a larger effective output budget.
    resolved_think = _resolve_think(conn, think)
    if resolved_think and num_predict:
        num_predict = min(int(num_predict * 1.8) + 400, 6000)
        payload["options"]["num_predict"] = num_predict
    payload["think"] = resolved_think
    return payload


def chat(
    conn: sqlite3.Connection,
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
    format: dict[str, Any] | str | None = None,
    model: str | None = None,
    temperature: float | None = None,
    num_ctx: int | None = None,
    num_predict: int | None = None,
    think: bool | None = None,
) -> dict[str, Any]:
    url = base_url(conn)
    payload = _chat_payload(
        conn, messages, tools=tools, format=format, model=model, temperature=temperature,
        num_ctx=num_ctx, num_predict=num_predict, think=think, stream=False,
    )
    try:
        with httpx.Client(timeout=_timeout()) as client:
            response = client.post(f"{url}/api/chat", json=payload)
            if response.status_code >= 400 and "think" in payload:
                payload.pop("think", None)
                response = client.post(f"{url}/api/chat", json=payload)
            if response.status_code >= 400:
                raise OllamaError(f"Ollama returned {response.status_code}: {response.text[:400]}")
            data = response.json()
    except httpx.HTTPError as exc:
        raise OllamaUnavailable(f"Ollama is not reachable: {exc}") from exc
    message = data.get("message") or {}
    return {
        "role": "assistant",
        "content": message.get("content", ""),
        "tool_calls": message.get("tool_calls") or [],
        "thinking": message.get("thinking"),
        "done_reason": data.get("done_reason"),
        "stats": {
            "eval_count": data.get("eval_count"),
            "eval_duration": data.get("eval_duration"),
            "total_duration": data.get("total_duration"),
        },
    }


def chat_stream(
    conn: sqlite3.Connection,
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
    format: dict[str, Any] | str | None = None,
    model: str | None = None,
    temperature: float | None = None,
    num_ctx: int | None = None,
    num_predict: int | None = None,
    think: bool | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield content deltas and the final tool calls from Ollama's stream.

    Closing this generator closes the HTTP stream, which cancels the model
    request. That is what makes UI cancellation safe.
    """
    url = base_url(conn)
    payload = _chat_payload(
        conn, messages, tools=tools, format=format, model=model, temperature=temperature,
        num_ctx=num_ctx, num_predict=num_predict, think=think, stream=True,
    )
    try:
        with httpx.Client(timeout=_timeout()) as client:
            for attempt in range(2):
                with client.stream("POST", f"{url}/api/chat", json=payload) as response:
                    if response.status_code >= 400:
                        body = response.read().decode("utf-8", errors="replace")[:400]
                        if attempt == 0 and "think" in payload and response.status_code == 400:
                            payload.pop("think", None)
                            continue
                        raise OllamaError(f"Ollama returned {response.status_code}: {body}")
                    for line in response.iter_lines():
                        if not line.strip():
                            continue
                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        message = data.get("message") or {}
                        yield {
                            "content": message.get("content") or "",
                            "tool_calls": message.get("tool_calls") or [],
                            "done": bool(data.get("done")),
                            "thinking": message.get("thinking"),
                        }
                    return
    except httpx.HTTPError as exc:
        raise OllamaUnavailable(f"Ollama is not reachable: {exc}") from exc


def embed(conn: sqlite3.Connection, texts: list[str], model: str | None = None) -> list[list[float]]:
    if not texts:
        return []
    url = base_url(conn)
    payload = {"model": model or embedding_model(conn), "input": texts}
    try:
        with httpx.Client(timeout=_timeout(120)) as client:
            response = client.post(f"{url}/api/embed", json=payload)
            if response.status_code >= 400:
                raise OllamaError(f"Embedding failed ({response.status_code}): {response.text[:300]}")
            data = response.json()
    except httpx.HTTPError as exc:
        raise OllamaUnavailable(f"Ollama is not reachable: {exc}") from exc
    embeddings = data.get("embeddings") or []
    if len(embeddings) != len(texts):
        raise OllamaError("Embedding response did not match the number of inputs")
    return embeddings
