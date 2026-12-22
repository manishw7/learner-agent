"""Missing resources must be 404, not a generic 400."""
from conftest import make_project


def test_missing_resources_return_404(client):
    endpoints = [
        "/api/projects/999999",
        "/api/mastery-paths/999999",
        "/api/books/999999",
        "/api/questions/999999",
        "/api/skills/999999",
        "/api/sessions/999999",
        "/api/capability-runs/999999",
    ]
    for endpoint in endpoints:
        response = client.get(endpoint)
        assert response.status_code == 404, (endpoint, response.status_code, response.text)
        assert response.json()["detail"]


def test_missing_nested_resources_return_404(client):
    project = make_project(client, "404 semantics")
    assert client.post("/api/flashcards/999999/review", json={"rating": 3}).status_code == 404
    assert client.post("/api/mastery-paths/999999/nodes", json={"name": "x"}).status_code == 404
    assert client.get(f"/api/projects/{project['id']}/reading/999999").status_code == 404


def test_unknown_capability_is_404_but_bad_input_is_400(client):
    project = make_project(client, "Capability errors")
    unknown = client.post(f"/api/projects/{project['id']}/capabilities/nope/run", json={})
    assert unknown.status_code == 404
    invalid = client.post(f"/api/projects/{project['id']}/capabilities/quiz/run", json={"kind": 123})
    assert invalid.status_code in {400, 422}
