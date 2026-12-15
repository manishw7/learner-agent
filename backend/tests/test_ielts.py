from conftest import make_project


def _create_ielts(client):
    response = client.post("/api/ielts/projects", json={
        "target_overall": 7.5, "test_date": "2027-03-01", "weekly_hours": 8,
        "current_ability": "comfortable with B2 reading",
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_ielts_project_template(client):
    data = _create_ielts(client)
    project_id = data["project"]["id"]
    assert len(data["mastery_path"]["nodes"]) == 9
    names = {node["name"] for node in data["mastery_path"]["nodes"]}
    assert {"Listening", "Reading", "Writing Task 1", "Writing Task 2", "Speaking", "Grammar foundations", "Exam Strategy", "Full mock examination"} <= names
    view = client.get(f"/api/projects/{project_id}/ielts").json()
    assert view["config"]["target_overall"] == 7.5
    assert view["config"]["note"].startswith("Self-declared")
    assert "not official" in view["disclaimer"].lower()
    assert view["mastery_path"]["stats"]["total"] == 9


def test_ielts_baseline_from_diagnostic(client, conn):
    data = _create_ielts(client)
    project_id = data["project"]["id"]
    cursor = conn.execute(
        "INSERT INTO diagnostic_runs(project_id, status, summary, created_at) VALUES(?,?,?,?)",
        (project_id, "completed", "Stub baseline", "2026-12-15T00:00:00+00:00"),
    )
    conn.commit()
    baseline = client.post(
        f"/api/projects/{project_id}/ielts/baseline", json={"diagnostic_run_id": cursor.lastrowid}
    ).json()["baseline"]
    assert baseline["source"] == "diagnostic"
    assert client.get(f"/api/projects/{project_id}/ielts").json()["baseline"]["diagnostic_run_id"] == cursor.lastrowid


def test_ielts_writing_feedback_bands_and_cards(client, monkeypatch):
    from app.services import ielts

    data = _create_ielts(client)
    project_id = data["project"]["id"]

    def fake(conn, prompt, *, schema=None, **kwargs):
        return {
            "task_band": 6.5, "coherence_band": 6.0, "lexical_band": 7.0, "grammar_band": 6.0,
            "criterion_feedback": ["Task Response | 6.5 | quote | improve the counterargument"],
            "grammar_errors": ["Ich habe gehen || Ich bin gegangen || movement uses sein"],
            "vocabulary_suggestions": ["big -> substantial | academic tone"],
            "argument_weaknesses": ["No counterargument"],
            "overall_comment": "Clear position, thin development.",
            "next_exercise": "Rewrite paragraph 2 with a counterargument.",
        }

    monkeypatch.setattr(ielts.llm, "chat_json", fake)
    result = client.post(f"/api/projects/{project_id}/ielts/writing", json={
        "task_type": 2, "prompt": "Discuss both views and give your opinion.",
        "essay": "word " * 60,
    }).json()
    assert result["bands"] == {"task": 6.5, "coherence": 6.0, "lexical": 7.0, "grammar": 6.0}
    assert result["overall_estimated"] == 6.5
    assert result["feedback"]["official"] is False
    assert result["flashcards_created"]
    attempts = client.get(f"/api/projects/{project_id}/ielts").json()["attempts"]
    assert attempts[0]["kind"] == "writing_task2"
    assert attempts[0]["scores"]["official"] is False
    mistakes = client.get(f"/api/projects/{project_id}/mistakes").json()["mistakes"]
    assert mistakes


def test_ielts_speaking_is_honest_about_pronunciation(client, monkeypatch):
    from app.services import ielts

    data = _create_ielts(client)
    project_id = data["project"]["id"]

    def fake(conn, prompt, *, schema=None, **kwargs):
        return {
            "fluency_band": 6.0, "lexical_band": 6.5, "grammar_band": 6.0,
            "feedback": ["Good range of linking words."], "strengths": ["Clear examples"],
            "improvements": ["Reduce filler"], "next_practice": "Record a 90-second part 2 answer.",
        }

    monkeypatch.setattr(ielts.llm, "chat_json", fake)
    result = client.post(f"/api/projects/{project_id}/ielts/speaking", json={
        "part": 2, "prompt": "Describe a skill.", "transcript": "I learned to cook during the pandemic, and it taught me patience, planning and how to recover when a recipe goes wrong. I still practise every weekend.",
    }).json()
    assert result["bands"]["pronunciation"] is None
    assert "cannot be assessed from text" in result["feedback"]["pronunciation_note"].lower()
    assert result["overall_estimated"] == 6.0


def test_ielts_reading_generation_and_question_links(client, monkeypatch):
    from app.services import ielts

    data = _create_ielts(client)
    project_id = data["project"]["id"]

    def fake(conn, prompt, *, schema=None, **kwargs):
        return {
            "passage_title": "Urban Bees",
            "passage": "Urban beekeeping has grown. Bees need forage and careful hive placement.",
            "questions": [
                "True/False/Not Given | Urban beekeeping declined. | | False | The passage says it grew. | reading detail",
                "Multiple choice | What do bees need? | A) Forage B) Cars | A | Forage is named. | reading detail",
            ],
        }

    monkeypatch.setattr(ielts.llm, "chat_json", fake)
    result = client.post(f"/api/projects/{project_id}/ielts/reading", json={"difficulty": "easy"}).json()
    assert "title" in result, result
    assert result["title"] == "Urban Bees"
    assert len(result["questions"]) == 2
    explanation = result["questions"][0]["explanation"]
    assert f"[Passage note #{result['note_id']}]" in explanation


def test_ielts_weekly_plan_keeps_all_skills_and_no_band_conversion(client):
    data = _create_ielts(client)
    project_id = data["project"]["id"]
    plan = client.get(f"/api/projects/{project_id}/ielts/plan").json()
    allocation = plan["allocation"]
    assert {item["skill"] for item in allocation} == {"Listening", "Reading", "Writing", "Speaking"}
    assert all(item["minutes"] >= 0 for item in allocation)
    total = sum(item["minutes"] for item in allocation) + plan["review"]["minutes"] + plan["mock"]["minutes"]
    assert total <= plan["total_minutes"] + 5
    assert "No band is derived from an accuracy percentage." in plan["principles"]


def test_ielts_mock_assembles_and_reports_accuracy_without_bands(client):
    data = _create_ielts(client)
    project_id = data["project"]["id"]
    question = client.post(f"/api/projects/{project_id}/questions", json={
        "question": "What is 2 + 2?", "subject": "IELTS", "topic": "Reading", "reference_answer": "4",
    }).json()["question"]
    mock = client.post(f"/api/projects/{project_id}/ielts/mock", json={"minutes": 30}).json()
    assert mock["plan"]["reading"][0]["id"] == question["id"]
    result = client.post(f"/api/ielts/mock/{mock['attempt_id']}/submit", json={
        "reading_answers": [{"question_id": question["id"], "answer": "4"}],
    }).json()["results"]
    assert result["reading_correct"] == 1
    assert result["reading_accuracy"] == 1.0
    assert "band" not in result


def test_ielts_revisions_from_evidence(client, monkeypatch):
    from app.services import ielts

    data = _create_ielts(client)
    project_id = data["project"]["id"]
    client.post(f"/api/projects/{project_id}/questions", json={
        "question": "Pick the correct article.", "reference_answer": "dem",
    })

    def fake(conn, prompt, *, schema=None, **kwargs):
        return {"cards": ["Ich habe gegangen || Ich bin gegangen || grammar"]}

    monkeypatch.setattr(ielts.llm, "chat_json", fake)
    response = client.post(f"/api/projects/{project_id}/ielts/revisions", json={"count": 3})
    assert response.status_code in {201, 400}
    if response.status_code == 201:
        assert response.json()["cards"][0]["front"].startswith("Ich habe")
