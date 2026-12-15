import json

from conftest import make_project

OUTLINE = [
    {"name": "Linear algebra", "kind": "concept", "explanation": "Vectors and matrices.",
     "objectives": ["Multiply matrices"], "prerequisites": []},
    {"name": "Calculus", "kind": "concept", "explanation": "Derivatives and integrals.",
     "objectives": ["Differentiate"], "prerequisites": ["Linear algebra"]},
    {"name": "Backpropagation", "kind": "procedure", "explanation": "The chain rule through a graph.",
     "objectives": ["Derive gradients"], "prerequisites": ["Calculus", "Linear algebra"]},
]


def _path(conn, project_id, extra=None):
    from app.services import mastery

    return mastery.create_from_outline(
        conn, project_id, title="Deep Learning", objective="Understand deep learning",
        nodes=[*OUTLINE, *(extra or [])],
    )


def test_mastery_arithmetic_is_recency_weighted_and_capped():
    from app.services import mastery

    assert mastery.compute_mastery([]) == 0
    assert mastery.compute_mastery([1.0]) == 0.5
    assert mastery.compute_mastery([1.0, 1.0]) == 0.8
    assert mastery.compute_mastery([1.0] * 5) == 1.0
    assert mastery.compute_mastery([0.0, 1.0]) > mastery.compute_mastery([1.0, 0.0])


def test_graph_creation_edges_and_cycle_prevention(client, conn):
    project = make_project(client, "Mastery graph")
    path = _path(conn, project["id"], extra=[
        {"name": "Cycle A", "prerequisites": ["Cycle B"]},
        {"name": "Cycle B", "prerequisites": ["Cycle A"]},
    ])
    nodes = {node["name"]: node for node in path["nodes"]}
    assert len(nodes) == 5
    assert {p["name"] for p in nodes["Backpropagation"]["prerequisites"]} == {"Calculus", "Linear algebra"}
    assert len(path["edges"]) == 4  # 3 acyclic + one direction of the cycle
    assert nodes["Linear algebra"]["locked"] is False
    assert nodes["Calculus"]["locked"] is True
    assert path["stats"]["total"] == 5


def test_evidence_updates_status_lock_and_verification(client, conn):
    from app.services import mastery

    project = make_project(client, "Mastery evidence")
    path = _path(conn, project["id"])
    linear = path["nodes"][0]
    result = mastery.record_evidence(conn, linear["id"], kind="practice", score=0.9, independent=True)
    assert result["status"] == "learning"  # one lucky answer is capped
    result = mastery.record_evidence(conn, linear["id"], kind="practice", score=0.9, independent=True)
    assert result["status"] == "demonstrated"
    assert result["verified"] == 0
    result = mastery.record_evidence(conn, linear["id"], kind="assessment", score=0.85, independent=True)
    assert result["status"] == "verified"
    refreshed = mastery.get_path(conn, path["id"])
    calculus = next(node for node in refreshed["nodes"] if node["name"] == "Calculus")
    assert calculus["locked"] is False

    backprop = next(node for node in refreshed["nodes"] if node["name"] == "Backpropagation")
    mastery.record_evidence(conn, backprop["id"], kind="practice", score=0.9)
    mastery.record_evidence(conn, backprop["id"], kind="practice", score=0.1)
    result = mastery.record_evidence(conn, backprop["id"], kind="practice", score=0.1)
    assert result["status"] == "needs_revision"


def test_learner_override_is_explicit_and_not_verified(client, conn):
    from app.services import mastery

    project = make_project(client, "Override")
    path = _path(conn, project["id"])
    node = path["nodes"][0]
    mastery.record_evidence(conn, node["id"], kind="practice", score=0.2)
    overridden = mastery.update_node(conn, node["id"], {"learner_override": True, "status": "demonstrated"})
    assert overridden["status"] == "demonstrated"
    assert overridden["verified"] == 0
    cleared = mastery.update_node(conn, node["id"], {"learner_override": False})
    assert cleared["status"] != "verified"


def test_prerequisite_editing_prevents_cycles(client, conn):
    from app.services import mastery

    project = make_project(client, "Prereqs")
    path = _path(conn, project["id"])
    nodes = path["nodes"]
    linear, calculus = nodes[0], nodes[1]
    mastery.set_prerequisites(conn, linear["id"], [calculus["id"]])  # would close a cycle
    edges = conn.execute("SELECT from_node_id, to_node_id FROM mastery_edges WHERE path_id = ?", (path["id"],)).fetchall()
    pairs = {(edge[0], edge[1]) for edge in edges}
    assert (calculus["id"], linear["id"]) not in pairs


def test_mastery_api_and_diagnostic_session(client, conn):
    project = make_project(client, "Mastery API")
    path = _path(conn, project["id"])
    node = path["nodes"][0]

    listed = client.get(f"/api/projects/{project['id']}/mastery-paths").json()["paths"]
    assert listed[0]["node_count"] == 3
    graph = client.get(f"/api/mastery-paths/{path['id']}").json()["path"]
    assert len(graph["nodes"]) == 3

    added = client.post(f"/api/mastery-paths/{path['id']}/nodes", json={"name": "Optimisation"}).json()["node"]
    patched = client.patch(f"/api/mastery-nodes/{added['id']}", json={"explanation": "Gradient descent."}).json()["node"]
    assert patched["explanation"] == "Gradient descent."
    linked = client.put(f"/api/mastery-nodes/{added['id']}/prerequisites", json={"prerequisite_ids": [node["id"]]}).json()["node"]
    assert linked["prerequisites"][0]["id"] == node["id"]
    evidence = client.post(f"/api/mastery-nodes/{added['id']}/evidence", json={"kind": "practice", "score": 0.8, "independent": True}).json()["node"]
    assert evidence["status"] == "learning"
    evidence = client.post(f"/api/mastery-nodes/{added['id']}/evidence", json={"kind": "practice", "score": 0.8, "independent": True}).json()["node"]
    assert evidence["status"] == "demonstrated"

    session = client.post(f"/api/mastery-nodes/{added['id']}/diagnostic-session").json()["session"]
    assert session["context"]["mastery_node_id"] == added["id"]
    assert session["messages"][0]["role"] == "assistant"
    assert session["messages"][0]["content"]

    assert client.delete(f"/api/mastery-paths/{path['id']}").status_code == 400
    assert client.delete(f"/api/mastery-paths/{path['id']}", params={"confirm": True}).json()["deleted"] is True


def test_practice_and_review_feed_mastery(client, conn):
    from app.db import now_iso
    from app.services import mastery

    project = make_project(client, "Mastery integration")
    path = _path(conn, project["id"])
    node = path["nodes"][0]

    cursor = conn.execute(
        "INSERT INTO exercises(project_id, kind, difficulty, prompt, expected_answer, rubric, verification, created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (project["id"], "math", "easy", "2+2?", "4", "exact",
         json.dumps({"type": "numeric", "value": "4", "tolerance": "0.01", "mastery_node_id": node["id"]}), now_iso()),
    )
    conn.commit()
    attempt = client.post(f"/api/exercises/{cursor.lastrowid}/attempts", json={"answer": "4"}).json()
    assert attempt["score"] == 1.0
    rows = conn.execute("SELECT * FROM mastery_evidence WHERE node_id = ? AND kind = 'practice'", (node["id"],)).fetchall()
    assert len(rows) == 1

    card = client.post(
        f"/api/projects/{project['id']}/flashcards",
        json={"front": "What is a matrix?", "back": "A rectangular array.", "tags": [f"mastery:{node['id']}"]},
    ).json()["card"]
    client.post(f"/api/flashcards/{card['id']}/review", json={"rating": 3})
    review_rows = conn.execute("SELECT * FROM mastery_evidence WHERE node_id = ? AND kind = 'review'", (node["id"],)).fetchall()
    assert len(review_rows) == 1
    assert review_rows[0]["independent"] == 1
