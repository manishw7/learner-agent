from conftest import make_project

from pydantic import BaseModel


def test_registry_rejects_and_logs_bad_calls(client, conn):
    from app.tools import default_registry

    project = make_project(client, "Tool safety")
    registry = default_registry()
    unknown = registry.execute("no_such_tool", {}, conn=conn, project_id=project["id"])
    assert unknown["ok"] is False
    malformed = registry.execute("calculate", "{not json", conn=conn, project_id=project["id"])
    assert malformed["ok"] is False
    invalid = registry.execute("calculate", {"expression": "__import__('os')"}, conn=conn, project_id=project["id"])
    assert invalid["ok"] is False
    rows = conn.execute("SELECT tool_name, status FROM tool_logs ORDER BY id").fetchall()
    assert [row["status"] for row in rows] == ["rejected", "rejected", "error"]
    assert rows[0]["tool_name"] == "no_such_tool"


def test_cross_project_argument_is_not_honoured(client, conn):
    from app.tools import default_registry

    project = make_project(client, "Scoped project")
    registry = default_registry()
    result = registry.execute("get_project_context", {"project_id": 999999}, conn=conn, project_id=project["id"])
    assert result["ok"] is True
    assert result["context"]["project"]["id"] == project["id"]


def test_no_destructive_tool_is_exposed():
    from app.tools import default_registry

    registry = default_registry()
    for spec in registry.specs():
        assert spec.permission != "destructive" or not spec.model_exposed


def test_duplicate_tool_calls_execute_once(conn, monkeypatch):
    from app.services import llm
    from app.tools.registry import ToolRegistry, ToolSpec

    class Args(BaseModel):
        value: int

    executions: list[int] = []

    def handler(ctx, args):
        executions.append(args.value)
        return {"ok": True, "value": args.value * 2}

    registry = ToolRegistry()
    registry.register(ToolSpec(name="double", description="Double a number", input_model=Args, handler=handler))
    responses = [
        {"tool_calls": [{"function": {"name": "double", "arguments": {"value": 21}}}], "content": ""},
        {"tool_calls": [{"function": {"name": "double", "arguments": {"value": 21}}}], "content": ""},
        {"tool_calls": [], "content": "The answer is 42."},
    ]
    monkeypatch.setattr(llm.ollama, "chat", lambda *args, **kwargs: responses.pop(0))
    result = llm.agent_loop(
        conn, project_id=None, system="test", history=[{"role": "user", "content": "double 21"}],
        registry=registry, max_iterations=3,
    )
    assert executions == [21]
    assert result["content"] == "The answer is 42."


def test_invalid_arguments_recover(conn, monkeypatch):
    from app.services import llm
    from app.tools.registry import ToolRegistry, ToolSpec

    class Args(BaseModel):
        value: int

    executions: list[int] = []

    def handler(ctx, args):
        executions.append(args.value)
        return {"ok": True, "value": args.value}

    registry = ToolRegistry()
    registry.register(ToolSpec(name="echo", description="Echo", input_model=Args, handler=handler))
    responses = [
        {"tool_calls": [{"function": {"name": "echo", "arguments": {"value": "not an int"}}}], "content": ""},
        {"tool_calls": [{"function": {"name": "echo", "arguments": {"value": 5}}}], "content": ""},
        {"tool_calls": [], "content": "Recovered."},
    ]
    monkeypatch.setattr(llm.ollama, "chat", lambda *args, **kwargs: responses.pop(0))
    result = llm.agent_loop(
        conn, project_id=None, system="test", history=[{"role": "user", "content": "echo"}],
        registry=registry, max_iterations=3,
    )
    assert executions == [5]
    assert result["content"] == "Recovered."
    rejected = conn.execute("SELECT COUNT(*) FROM tool_logs WHERE status = 'rejected'").fetchone()[0]
    assert rejected == 1


def test_tool_loop_is_bounded(conn, monkeypatch):
    from app.services import llm
    from app.tools.registry import ToolRegistry, ToolSpec

    class Args(BaseModel):
        value: int

    registry = ToolRegistry()
    registry.register(ToolSpec(name="loop", description="Loop", input_model=Args, handler=lambda ctx, args: {"ok": True}))
    responses = [
        {"tool_calls": [{"function": {"name": "loop", "arguments": {"value": 1}}}], "content": ""},
        {"tool_calls": [{"function": {"name": "loop", "arguments": {"value": 2}}}], "content": ""},
        {"tool_calls": [], "content": "Limit reached, final answer."},
    ]
    calls = []
    def fake_chat(*args, **kwargs):
        calls.append(kwargs.get("tools"))
        return responses.pop(0)
    monkeypatch.setattr(llm.ollama, "chat", fake_chat)
    result = llm.agent_loop(
        conn, project_id=None, system="test", history=[{"role": "user", "content": "go"}],
        registry=registry, max_iterations=2,
    )
    assert result["content"] == "Limit reached, final answer."
    assert len(calls) == 3
