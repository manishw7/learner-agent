import json

from conftest import make_project


def test_diagnostic_scoring_and_classification():
    from app.services.diagnostic import classify, similarity

    assert similarity("Paris is the capital of France", "The capital of France is Paris") > 0.55
    assert similarity("42", "the answer is 42") >= 0.85
    assert classify(0.8, 0, "a real answer") == "independent"
    assert classify(0.8, 2, "a real answer") == "with_hint"
    assert classify(0.0, 0, "") == "unsolved"
    assert classify(0.1, 0, "nonsense") == "unsolved"
    assert classify(0.9, 4, "full answer after explanation") == "with_hint"


def test_memory_search_ranks_relevant_and_stays_scoped(client, conn):
    from app.services import memory

    german = make_project(client, "German")
    ml = make_project(client, "ML")
    memory.add_memory(conn, project_id=german["id"], layer="project", content="Accusative case uses 'den' for masculine nouns", embed=False)
    memory.add_memory(conn, project_id=german["id"], layer="project", content="Coffee vocabulary: der Kaffee", embed=False)
    memory.add_memory(conn, project_id=ml["id"], layer="project", content="Gradient descent updates weights using the learning rate", embed=False)
    memory.add_memory(conn, project_id=None, layer="learner", content="The learner prefers concise explanations with examples", embed=False)

    results = memory.search(conn, project_id=german["id"], query="accusative masculine article", limit=5)
    assert results
    assert "Accusative" in results[0]["content"]
    assert all("Gradient descent" not in item["content"] for item in results)
    learner_results = memory.search(conn, project_id=german["id"], query="concise explanations preference", limit=5)
    assert any(item["layer"] == "learner" for item in learner_results)


def test_plan_prioritises_reviews_and_respects_budget(client, conn):
    from app.db import now_iso
    from app.services import flashcards

    project = make_project(client, "Planning")
    stamp = now_iso()
    cur = conn.execute(
        "INSERT INTO curricula(project_id, title, created_at) VALUES(?,?,?)",
        (project["id"], "Roadmap", stamp),
    )
    module = conn.execute(
        "INSERT INTO modules(curriculum_id, project_id, title, order_index, created_at, updated_at) VALUES(?,?,?,?,?,?)",
        (cur.lastrowid, project["id"], "Basics", 0, stamp, stamp),
    )
    conn.execute(
        "INSERT INTO lessons(module_id, project_id, title, order_index, created_at, updated_at) VALUES(?,?,?,?,?,?)",
        (module.lastrowid, project["id"], "First lesson", 0, stamp, stamp),
    )
    conn.commit()
    for index in range(5):
        flashcards.create_card(conn, project_id=project["id"], front=f"Q{index}", back=f"A{index}")

    plan = client.get(f"/api/projects/{project['id']}/plan", params={"minutes": 30}).json()
    types = [item["type"] for item in plan["items"]]
    assert "review" in types
    assert "lesson" in types
    review = next(item for item in plan["items"] if item["type"] == "review")
    assert review["card_count"] == 5
    assert plan["minutes_planned"] <= 30

    tiny = client.get(f"/api/projects/{project['id']}/plan", params={"minutes": 6}).json()
    assert tiny["items"][0]["type"] == "review"


def test_analytics_contract(client):
    project = make_project(client, "Analytics")
    data = client.get(f"/api/projects/{project['id']}/analytics").json()
    for key in ("reviews_per_day", "practice_accuracy_per_day", "mastery", "calibration", "verified_assessments"):
        assert key in data
    assert data["labels"]["verified"].startswith("Independent")
    overview = client.get("/api/analytics/overview").json()
    assert overview["project_count"] == 1


def test_xp_levels():
    from app.services.xp import level_for_xp

    assert level_for_xp(0)["level"] == 1
    assert level_for_xp(50)["level"] == 2
    assert level_for_xp(200)["level"] == 3
    assert level_for_xp(200)["next_level_at"] == 450


def test_data_survives_new_app_instance(client):
    project = make_project(client, "Persistence")
    client.post(f"/api/projects/{project['id']}/flashcards", json={"front": "Survives?", "back": "Yes"})

    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as second_client:
        cards = second_client.get(f"/api/projects/{project['id']}/flashcards").json()["cards"]
        assert cards[0]["front"] == "Survives?"
        sessions = second_client.get(f"/api/projects/{project['id']}/sessions").json()["sessions"]
        assert sessions == []


def test_search_command_palette(client):
    project = make_project(client, "Command target")
    results = client.get("/api/search", params={"q": "Command"}).json()["results"]
    assert results[0]["type"] == "project"
    assert results[0]["path"] == f"/projects/{project['id']}"


def test_tools_endpoint_lists_registry(client):
    tools = client.get("/api/tools").json()["tools"]
    names = {tool["name"] for tool in tools}
    assert {"calculate", "save_mistake", "search_documents", "get_due_reviews"} <= names
    assert all("permission" in tool for tool in tools)
