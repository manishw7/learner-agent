import json

import pytest

from conftest import make_project


def _insert_exercise(conn, project_id, verification, prompt="Solve the problem", expected="42"):
    from app.db import now_iso

    cursor = conn.execute(
        "INSERT INTO exercises(project_id, kind, difficulty, prompt, expected_answer, rubric, verification, created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (project_id, "math", "medium", prompt, expected, "Full credit for the correct value.", json.dumps(verification), now_iso()),
    )
    conn.commit()
    return cursor.lastrowid


def test_numeric_verification_and_mistake(client, conn):
    project = make_project(client, "GRE quant")
    exercise_id = _insert_exercise(conn, project["id"], {"type": "numeric", "value": "42", "tolerance": "0.01"})
    correct = client.post(f"/api/exercises/{exercise_id}/attempts", json={"answer": "The answer is 42", "hint_level": 0}).json()
    assert correct["score"] == 1.0
    assert correct["xp_awarded"] == 6
    assert correct["mistake_id"] is None

    wrong = client.post(f"/api/exercises/{exercise_id}/attempts", json={"answer": "41", "hint_level": 2}).json()
    assert wrong["score"] == 0.0
    assert wrong["mistake_id"] is not None
    mistakes = client.get(f"/api/projects/{project['id']}/mistakes").json()["mistakes"]
    assert len(mistakes) == 1
    assert mistakes[0]["hint_level"] == 2


def test_code_exercise_sandbox(client, conn):
    project = make_project(client, "Programming")
    exercise_id = _insert_exercise(
        conn, project["id"],
        {"type": "code", "tests": "assert add(2, 3) == 5\nassert add(-1, 1) == 0"},
        prompt="Write add(a, b).", expected="def add(a, b): return a + b",
    )
    good = client.post(
        f"/api/exercises/{exercise_id}/attempts",
        json={"answer": "def add(a, b):\n    return a + b"},
    ).json()
    assert good["score"] == 1.0, good
    bad = client.post(
        f"/api/exercises/{exercise_id}/attempts",
        json={"answer": "def add(a, b):\n    return a - b"},
    ).json()
    assert bad["score"] == 0.0
    assert bad["mistake_id"] is not None


def test_calculate_rejects_unsafe_code():
    from app.services.computation import CalculationError, calculate

    assert calculate("sqrt(16) + 2*3")["value"] == 10
    assert calculate("(3 + 4) * 2")["value"] == 14
    for expression in ["__import__('os').system('id')", "open('/etc/passwd')", "2 ** 10000", "x + 1"]:
        with pytest.raises(CalculationError):
            calculate(expression)


def test_sandbox_basic_and_failure():
    from app.services import sandbox

    ok = sandbox.run_python("print(6 * 7)")
    assert ok["ok"] is True
    assert ok["stdout"].strip() == "42"
    failed = sandbox.run_python("assert 1 == 2, 'nope'")
    assert failed["ok"] is False
    assert "nope" in failed["stderr"]


def test_sandbox_timeout(monkeypatch):
    from app import config
    from app.services import sandbox

    monkeypatch.setattr(config, "SANDBOX_TIMEOUT_SECONDS", 1)
    result = sandbox.run_python("while True:\n    pass")
    assert result["timed_out"] is True or result["ok"] is False


def test_practice_kinds_are_real(client):
    kinds = client.get("/api/practice/kinds").json()["kinds"]
    ids = {kind["id"] for kind in kinds}
    assert {"quiz", "coding", "math", "german_dialogue", "ielts_writing", "gre_quant"} <= ids
