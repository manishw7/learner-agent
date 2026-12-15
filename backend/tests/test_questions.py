from conftest import make_project


def test_question_crud_and_duplicate_detection(client):
    project = make_project(client, "Question bank")
    first = client.post(f"/api/projects/{project['id']}/questions", json={
        "question": "What is the derivative of x^2?",
        "question_type": "short_answer",
        "topic": "calculus",
        "reference_answer": "2x",
        "explanation": "Power rule.",
        "tags": ["calculus"],
    }).json()
    assert first["duplicate"] is False
    second = client.post(f"/api/projects/{project['id']}/questions", json={
        "question": "  what IS the derivative of x^2 ",
        "topic": "calculus",
    }).json()
    assert second["duplicate"] is True
    assert second["question"]["id"] == first["question"]["id"]

    listing = client.get(f"/api/projects/{project['id']}/questions").json()
    assert len(listing["questions"]) == 1
    assert listing["questions"][0]["topic"] == "calculus"
    assert listing["stats"]["total"] == 1

    filtered = client.get(f"/api/projects/{project['id']}/questions", params={"search": "derivative"}).json()["questions"]
    assert len(filtered) == 1
    assert client.get(f"/api/projects/{project['id']}/questions", params={"topic": "grammar"}).json()["questions"] == []

    updated = client.patch(f"/api/questions/{first['question']['id']}", json={"difficulty": "hard"}).json()["question"]
    assert updated["difficulty"] == "hard"
    assert client.delete(f"/api/questions/{first['question']['id']}").json()["deleted"] is True
    assert client.get(f"/api/projects/{project['id']}/questions").json()["questions"] == []


def test_numeric_attempts_update_review_status(client):
    project = make_project(client, "Numeric questions")
    question = client.post(f"/api/projects/{project['id']}/questions", json={
        "question": "What is 17*23 + 5?", "reference_answer": "396",
    }).json()["question"]
    result = client.post(f"/api/questions/{question['id']}/attempts", json={"answer": "the answer is 396"}).json()
    assert result["attempt"]["score"] == 1.0
    assert result["review_status"] == "review"
    second = client.post(f"/api/questions/{question['id']}/attempts", json={"answer": "396"}).json()
    assert second["review_status"] == "mastered"
    wrong = client.post(f"/api/questions/{question['id']}/attempts", json={"answer": "42"}).json()
    assert wrong["attempt"]["score"] == 0.0
    assert wrong["review_status"] == "learning"


def test_open_answer_falls_back_honestly_without_model(client):
    project = make_project(client, "Fallback grading")
    question = client.post(f"/api/projects/{project['id']}/questions", json={
        "question": "Explain what a derivative measures.",
        "reference_answer": "the instantaneous rate of change",
    }).json()["question"]
    result = client.post(f"/api/questions/{question['id']}/attempts", json={
        "answer": "It is the instantaneous rate of change at a point.",
    }).json()
    assert "local model is unavailable" in result["attempt"]["feedback"]
    assert 0 <= result["attempt"]["score"] <= 0.8


def test_question_routes_to_practice_and_flashcards(client):
    project = make_project(client, "Question routing")
    question = client.post(f"/api/projects/{project['id']}/questions", json={
        "question": "Which article precedes dative masculine 'Mann'?",
        "reference_answer": "dem",
        "tags": ["german", "dative"],
    }).json()["question"]
    exercise = client.post(f"/api/questions/{question['id']}/to-practice", json={"kind": "quiz"}).json()["exercise"]
    assert exercise["prompt"] == question["question"]
    assert "expected_answer" not in exercise
    card = client.post(f"/api/questions/{question['id']}/to-flashcard").json()["card"]
    assert card["front"] == question["question"]
    assert "dem" in card["back"]
    assert card["source"] == "question_bank"


def test_question_from_mistake(client, conn):
    from app.services import mistakes

    project = make_project(client, "Question from mistake")
    mistake_id = mistakes.record_mistake(
        conn, project_id=project["id"], task="Dative article for Mann?",
        learner_answer="der", correct_explanation="dem", error_category="conceptual",
        related_concepts=["dative"], retest_question="Which article is dative masculine?",
    )
    question = client.post(f"/api/projects/{project['id']}/questions/from-mistake", json={"mistake_id": mistake_id}).json()["question"]
    assert question["source_kind"] == "mistake"
    assert question["source_id"] == mistake_id
    assert question["reference_answer"] == "dem"
    assert question["tags"] == ["dative"]
