"""Typed tool registry.

Every tool has a Pydantic input schema, an explicit permission level and a
handler. Only model-exposed tools are offered to the local LLM. All calls are
validated, executed in-process and logged to tool_logs.
"""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from typing import Any, Callable, Literal

from pydantic import BaseModel, ValidationError

from ..db import json_dumps, now_iso

Permission = Literal["read", "write", "execute", "destructive"]


@dataclass
class ToolContext:
    conn: sqlite3.Connection
    project_id: int | None = None


@dataclass
class ToolSpec:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[ToolContext, BaseModel], dict[str, Any]]
    permission: Permission = "read"
    model_exposed: bool = True


class ToolRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._specs:
            raise ValueError(f"Tool already registered: {spec.name}")
        self._specs[spec.name] = spec

    def names(self) -> list[str]:
        return sorted(self._specs)

    def spec(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def specs(self, exposed_only: bool = True) -> list[ToolSpec]:
        values = [spec for spec in self._specs.values() if spec.model_exposed or not exposed_only]
        return sorted(values, key=lambda spec: spec.name)

    def ollama_specs(self) -> list[dict[str, Any]]:
        tools = []
        for spec in self.specs(exposed_only=True):
            schema = spec.input_model.model_json_schema()
            schema.pop("title", None)
            tools.append({
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": schema,
                },
            })
        return tools

    def _log(
        self,
        conn: sqlite3.Connection,
        project_id: int | None,
        name: str,
        raw_args: Any,
        status: str,
        result: Any,
        duration_ms: int,
        error: str | None = None,
    ) -> None:
        try:
            conn.execute(
                "INSERT INTO tool_logs(project_id, tool_name, args, status, result_summary, duration_ms, error, created_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (
                    project_id, name, json_dumps(raw_args)[:2000], status,
                    json_dumps(result)[:800] if not isinstance(result, str) else result[:800],
                    duration_ms, error, now_iso(),
                ),
            )
            conn.commit()
        except sqlite3.Error:
            pass

    def execute(
        self,
        name: str,
        raw_args: dict[str, Any] | str,
        *,
        conn: sqlite3.Connection,
        project_id: int | None = None,
    ) -> dict[str, Any]:
        started = time.monotonic()
        spec = self._specs.get(name)
        if not spec:
            result = {"ok": False, "error": f"Unknown tool: {name}"}
            self._log(conn, project_id, name, raw_args, "rejected", result, 0, result["error"])
            return result
        if isinstance(raw_args, str):
            try:
                raw_args = json.loads(raw_args or "{}")
            except json.JSONDecodeError:
                result = {"ok": False, "error": "Tool arguments were not valid JSON"}
                self._log(conn, project_id, name, raw_args, "rejected", result,
                          int((time.monotonic() - started) * 1000), result["error"])
                return result
        if not isinstance(raw_args, dict):
            result = {"ok": False, "error": "Tool arguments must be an object"}
            self._log(conn, project_id, name, str(raw_args), "rejected", result,
                      int((time.monotonic() - started) * 1000), result["error"])
            return result
        try:
            args = spec.input_model.model_validate(raw_args)
        except ValidationError as exc:
            result = {"ok": False, "error": "Invalid arguments", "details": exc.errors(include_url=False)}
            self._log(conn, project_id, name, raw_args, "rejected", {"error": "Invalid arguments"},
                      int((time.monotonic() - started) * 1000), "Invalid arguments")
            return result

        status = "ok"
        error: str | None = None
        try:
            result = spec.handler(ToolContext(conn=conn, project_id=project_id), args)
            if not isinstance(result, dict):
                result = {"ok": True, "result": result}
        except Exception as exc:  # noqa: BLE001 - surfaced to the model and logged
            status = "error"
            error = f"{type(exc).__name__}: {exc}"
            result = {"ok": False, "error": error}
        duration_ms = int((time.monotonic() - started) * 1000)
        self._log(conn, project_id, name, raw_args, status, result, duration_ms, error)
        return result


def summarize_result(result: dict[str, Any], limit: int = 500) -> str:
    text = json.dumps(result, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 1] + "…"
