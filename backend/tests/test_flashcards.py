from conftest import make_project


def test_review_persists_and_schedules(client):
    project = make_project(client, "GRE")
    created = client.post(
        f"/api/projects/{project['id']}/flashcards",
        json={"front": "What is 2 + 2?", "back": "4", "tags": ["arithmetic"]},
    ).json()["card"]
    card_id = created["id"]
    counts = client.get(f"/api/projects/{project['id']}/review-queue").json()["counts"]
    assert counts["due"] == 1
    first = client.post(f"/api/flashcards/{card_id}/review", json={"rating": 3}).json()["card"]
    second = client.post(f"/api/flashcards/{card_id}/review", json={"rating": 3}).json()["card"]
    assert second["reps"] == 2
    assert second["due"] >= first["due"]
    history = client.get(f"/api/projects/{project['id']}/review-history").json()["reviews"]
    assert len(history) == 2
    assert client.post(f"/api/flashcards/{card_id}/review", json={"rating": 5}).status_code == 422


def test_again_vs_easy_intervals(client, conn):
    from app.services import flashcards

    project = make_project(client, "Physics")
    again_card = flashcards.create_card(conn, project_id=project["id"], front="F1", back="B1")
    easy_card = flashcards.create_card(conn, project_id=project["id"], front="F2", back="B2")
    again = flashcards.review(conn, again_card["id"], 1)
    easy = flashcards.review(conn, easy_card["id"], 4)
    assert easy["due"] > again["due"]
    assert again["state_after"] in {"learning", "relearning"}


def test_card_edit_delete_export(client):
    project = make_project(client, "History")
    card = client.post(
        f"/api/projects/{project['id']}/flashcards", json={"front": "Magna Carta year?", "back": "1215"}
    ).json()["card"]
    updated = client.patch(f"/api/flashcards/{card['id']}", json={"back": "1215 (England)"}).json()["card"]
    assert updated["back"] == "1215 (England)"
    export = client.get(f"/api/projects/{project['id']}/flashcards/export")
    assert "Magna Carta year?" in export.text
    assert client.delete(f"/api/flashcards/{card['id']}").json()["deleted"] is True
    assert client.get(f"/api/projects/{project['id']}/flashcards").json()["cards"] == []


def test_mistake_becomes_card(client, conn):
    from app.services import mistakes

    project = make_project(client, "German")
    mistake_id = mistakes.record_mistake(
        conn, project_id=project["id"], task="Dative article for 'dem Mann'?",
        learner_answer="der Mann", correct_explanation="Dative masculine is 'dem Mann'.",
        error_category="conceptual", related_concepts=["dative"],
    )
    response = client.post(f"/api/mistakes/{mistake_id}/make-card")
    assert response.status_code == 201
    card = response.json()["card"]
    assert card["source"] == "mistake"
    again = client.post(f"/api/mistakes/{mistake_id}/make-card")
    assert again.json()["card"]["id"] == card["id"]
