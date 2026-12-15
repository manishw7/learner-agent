"""Thin, synchronous client for the local Ollama server.

Only 127.0.0.1 is ever contacted. There is no cloud fallback anywhere in the
codebase: if Ollama is unavailable the caller gets an explicit error.
"""
from __future__ import annotations

import sqlite3
from typing import Any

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
    think: bool = False,
) -> dict[str, Any]:
    url = base_url(conn)
    payload: dict[str, Any] = {
        "model": model or chat_model(conn),
        "messages": messages,
        "stream": False,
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
    # Qwen 3.5 can spend most of its output budget on hidden reasoning. The
    # teacher needs visible answers; reasoning is opt-in. Older Ollama builds
    # that reject the field are handled by the retry below.
    payload["think"] = bool(think)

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
