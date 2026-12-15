from conftest import make_project

from pydantic import BaseModel


def test_catalog_declares_complete_capabilities():
    from app.services.capabilities import default_capabilities

    catalog = default_capabilities().catalog()
    names = {item["name"] for item in catalog}
    assert {
        "chat", "ask_questions", "quiz", "mastery_path", "immersive_reading",
        "solve", "research_local", "visualize", "course_study", "practice", "exam",
    } <= names
    for item in catalog:
        assert item["description"]
        assert item["purpose"]
        assert item["input_schema"]["properties"] is not None
        assert item["required_context"]
        assert item["stages"]
        assert item["permissions"]
        assert item["reasoning"] in {"fast", "deep", "either"}
        assert item["error_recovery"]


def test_declared_tools_exist_in_the_tool_registry():
    from app.services.capabilities import default_capabilities
    from app.tools import default_registry

    available = set(default_registry().names())
    for item in default_capabilities().catalog():
        missing = set(item["tools"]) - available
        assert not missing, f"{item['name']} declares unknown tools {missing}"


def test_registry_validates_and_persists_runs(client, conn):
    from app.services.capabilities import CapabilityRegistry, CapabilitySpec

    class FakeInput(BaseModel):
        value: int

    def handler(ctx, args):
        ctx.stage("compute")
        return {"doubled": args.value * 2}

    registry = CapabilityRegistry()
    registry.register(CapabilitySpec(
        name="fake", label="Fake", description="test", purpose="test",
        input_model=FakeInput, handler=handler, stages=("compute",),
    ))
    project = make_project(client, "Capability persistence")
    result = registry.run(conn, project["id"], "fake", {"value": 21})
    assert result["output"] == {"doubled": 42}
    assert result["stages"] == ["compute"]
    row = conn.execute("SELECT * FROM capability_runs WHERE id = ?", (result["run_id"],)).fetchone()
    assert row["status"] == "completed"
    assert row["capability"] == "fake"
    assert '"doubled": 42' in row["output"]


def test_registry_records_failures_and_rejects_bad_input(client, conn):
    import pytest

    from app.services.capabilities import CapabilityError, CapabilityRegistry, CapabilitySpec

    class FakeInput(BaseModel):
        value: int

    def handler(ctx, args):
        raise RuntimeError("model exploded")

    registry = CapabilityRegistry()
    registry.register(CapabilitySpec(
        name="boom", label="Boom", description="test", purpose="test",
        input_model=FakeInput, handler=handler,
    ))
    project = make_project(client, "Capability failure")
    with pytest.raises(RuntimeError):
        registry.run(conn, project["id"], "boom", {"value": 1})
    row = conn.execute("SELECT status, error FROM capability_runs ORDER BY id DESC LIMIT 1").fetchone()
    assert row["status"] == "failed"
    assert "model exploded" in row["error"]
    with pytest.raises(CapabilityError):
        registry.run(conn, project["id"], "boom", {"value": "not an int"})
    with pytest.raises(CapabilityError):
        registry.run(conn, project["id"], "missing", {})


def test_capability_endpoint_and_failed_run_history(client):
    project = make_project(client, "Capability API")
    catalog = client.get("/api/capabilities").json()["capabilities"]
    assert catalog
    assert client.post(f"/api/projects/{project['id']}/capabilities/nope/run", json={}).status_code == 404
    # The local model is unreachable in tests: the capability fails honestly and is recorded.
    failed = client.post(f"/api/projects/{project['id']}/capabilities/quiz/run", json={"kind": "quiz"})
    assert failed.status_code == 503
    runs = client.get(f"/api/projects/{project['id']}/capability-runs").json()["runs"]
    assert runs[0]["capability"] == "quiz"
    assert runs[0]["status"] == "failed"
    detail = client.get(f"/api/capability-runs/{runs[0]['id']}").json()["run"]
    assert detail["error"]


def test_chat_capability_refuses_foreign_session(client):
    first = make_project(client, "Capability owner")
    second = make_project(client, "Capability intruder")
    foreign = client.post(f"/api/projects/{second['id']}/sessions", json={"mode": "socratic"}).json()["session"]
    response = client.post(
        f"/api/projects/{first['id']}/capabilities/chat/run",
        json={"message": "hello", "session_id": foreign["id"]},
    )
    assert response.status_code == 400
    assert "another project" in response.json()["detail"]


def test_exam_capability_and_submission(client, conn):
    from app.services.capabilities import CapabilityError, default_capabilities, submit_exam

    registry = default_capabilities()
    project = make_project(client, "Exam capability")
    empty = client.post(
        f"/api/projects/{project['id']}/capabilities/exam/run", json={"question_count": 2, "minutes": 10}
    )
    assert empty.status_code == 400
    assert "Question Bank is empty" in empty.json()["detail"]

    ids = []
    for index, answer in enumerate(["42", "Einstein"]):
        question = client.post(f"/api/projects/{project['id']}/questions", json={
            "question": f"Exam question {index + 1}: what is the answer?",
            "reference_answer": answer,
        }).json()["question"]
        ids.append(question["id"])

    run = registry.run(conn, project["id"], "exam", {"question_count": 2, "minutes": 10})
    output = run["output"]
    assert output["awaiting_submission"] is True
    assert set(output["question_ids"]) == set(ids)
    assert all("reference_answer" not in item for item in output["questions"])

    submitted = submit_exam(conn, run["run_id"], [
        {"question_id": ids[0], "answer": "42"},
        {"question_id": ids[1], "answer": "Einstein"},
    ])
    assert submitted["awaiting_submission"] is False
    assert len(submitted["results"]) == 2
    assert submitted["average_score"] >= 0.5
    import pytest

    with pytest.raises(CapabilityError):
        submit_exam(conn, run["run_id"], [])
