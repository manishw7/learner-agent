from conftest import make_project


def test_create_and_feasibility(client):
    response = client.post("/api/projects", json={
        "name": "German", "objective": "Reach B2", "start_level": "A0", "target_level": "B2",
        "deadline": "2027-12-15", "weekly_minutes": 420,
    })
    assert response.status_code == 201
    data = response.json()
    assert data["project"]["name"] == "German"
    assert data["feasibility"]["available_hours"] > 0
    assert data["feasibility"]["estimated_hours"] == 600


def test_tight_timeline_produces_honest_warning(client):
    response = client.post("/api/projects", json={
        "name": "Rushed German", "start_level": "A1", "target_level": "B2",
        "deadline": "2026-12-30", "weekly_minutes": 120,
    })
    assert response.status_code == 201
    warnings = response.json()["feasibility"]["warnings"]
    assert any("tight" in warning.lower() for warning in warnings)


def test_project_isolation(client, conn):
    from app.services import memory

    first = make_project(client, "German")
    second = make_project(client, "Machine Learning")
    memory.add_memory(conn, project_id=first["id"], layer="project", content="German dative case confusion", embed=False)
    memory.add_memory(conn, project_id=second["id"], layer="project", content="Backpropagation chain rule", embed=False)

    german = client.get("/api/memories", params={"project_id": first["id"]}).json()["memories"]
    ml = client.get("/api/memories", params={"project_id": second["id"]}).json()["memories"]
    assert any("dative" in item["content"] for item in german)
    assert not any("backprop" in item["content"].lower() for item in german)
    assert any("chain rule" in item["content"] for item in ml)
    assert not any("dative" in item["content"] for item in ml)


def test_update_archive_restore(client):
    project = make_project(client, "IELTS")
    response = client.patch(f"/api/projects/{project['id']}", json={"objective": "Band 8 in IELTS Academic"})
    assert response.json()["objective"].startswith("Band 8")
    assert client.post(f"/api/projects/{project['id']}/archive").json()["status"] == "archived"
    assert client.get("/api/projects").json()["projects"] == []
    assert client.get("/api/projects", params={"include_archived": True}).json()["projects"][0]["id"] == project["id"]
    assert client.post(f"/api/projects/{project['id']}/restore").json()["status"] == "active"


def test_project_delete_requires_confirmation(client):
    project = make_project(client, "Temporary")
    assert client.delete(f"/api/projects/{project['id']}").status_code == 400
    assert client.delete(f"/api/projects/{project['id']}", params={"confirm": True}).json()["deleted"] is True
    assert client.get("/api/projects").json()["projects"] == []


def test_context_panel_and_plan(client):
    project = make_project(client, "Deep Learning")
    context = client.get(f"/api/projects/{project['id']}/context").json()
    assert context["project"]["id"] == project["id"]
    assert context["stats"]["lessons_total"] == 0
    plan = client.get(f"/api/projects/{project['id']}/plan", params={"minutes": 20}).json()
    assert plan["minutes_requested"] == 20
    assert any(item["type"] == "curriculum" for item in plan["items"])
