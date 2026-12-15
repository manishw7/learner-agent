from pathlib import Path

from conftest import make_project


def _upload(client, project_id, name, content):
    response = client.post(
        f"/api/projects/{project_id}/documents",
        files={"file": (name, content.encode(), "text/markdown")},
        data={"title": "Attention notes"},
    )
    assert response.status_code == 201, response.text
    return response.json()["document"]["id"]


def _outline():
    return {
        "title": "Attention Book",
        "description": "A short book about attention.",
        "chapters": [
            {"title": "Basics", "summary": "Attention basics", "sections": [
                {"title": "Why attention", "focus": "motivation"},
                {"title": "Softmax", "focus": "normalisation"},
            ]},
            {"title": "Transformers", "summary": "Scaling up", "sections": [
                {"title": "Multi-head", "focus": "heads"},
            ]},
        ],
    }


def _section():
    return {
        "content": "Attention weighs tokens [S1]. General knowledge (not in your sources): this is a stub.\n\nCheck: what does softmax do?",
        "citations": ["S1", "S9"],
        "key_points": ["Attention weighs tokens"],
    }


def test_book_creation_section_generation_and_export(client, conn, monkeypatch):
    from app.services import books

    project = make_project(client, "Book project")
    document_id = _upload(client, project["id"], "attention.md", "# Attention\nAttention lets a model weigh tokens. Softmax normalises scores.")

    calls = {"count": 0}

    def fake_chat_json(conn_arg, prompt, *, schema=None, **kwargs):
        calls["count"] += 1
        return _outline() if schema is books.OUTLINE_SCHEMA else _section()

    monkeypatch.setattr(books.llm, "chat_json", fake_chat_json)
    book = books.create_book(conn, project["id"], document_ids=[document_id])
    assert book["title"] == "Attention Book"
    assert len(book["chapters"]) == 2
    assert book["progress"]["total_sections"] == 3

    listed = books.list_books(conn, project["id"])
    assert listed[0]["section_count"] == 3
    assert listed[0]["ready_count"] == 0

    section_id = book["chapters"][0]["sections"][0]["id"]
    generated = books.generate_section(conn, section_id)
    assert "[S1]" not in generated["content"]
    assert "Attention notes" in generated["content"]
    assert "[S9]" not in generated["content"]
    assert "did not match supplied sources" in generated["content"]
    assert generated["citations"][0]["document_id"] == document_id
    assert generated["citations"][0]["page"] is None

    edited = books.update_section(conn, section_id, "Edited by the learner.")
    assert edited["content"] == "Edited by the learner."

    progress = books.mark_read(conn, book["id"], section_id)
    assert progress["sections_read"] >= 1

    exported = books.export_markdown(conn, book["id"])
    assert "# Attention Book" in exported
    assert "## Basics" in exported
    assert "Edited by the learner." in exported

    path = books.link_mastery_path(conn, book["id"])
    assert len(path["nodes"]) == 2
    assert path["nodes"][1]["prerequisites"][0]["name"] == "Basics"

    assert books.delete_book(conn, book["id"]) is True
    assert books.list_books(conn, project["id"]) == []


def test_book_requires_owned_documents(client, conn):
    import pytest

    from app.services import books

    project = make_project(client, "Book validation")
    with pytest.raises(books.BookError):
        books.create_book(conn, project["id"], document_ids=[])
    with pytest.raises(books.BookError):
        books.create_book(conn, project["id"], document_ids=[999999])


def test_reading_session_progress_highlights_and_search(client):
    project = make_project(client, "Reading project")
    document_id = _upload(client, project["id"], "attention.md", "# Attention\nScaled dot-product attention divides by sqrt(d). Softmax normalises.")

    state = client.get(f"/api/projects/{project['id']}/reading/{document_id}").json()
    assert state["session"]["document"]["id"] == document_id
    assert state["chunks"]
    chunk_id = state["chunks"][0]["id"]

    progressed = client.post(
        f"/api/projects/{project['id']}/reading/{document_id}/progress", json={"chunk_id": chunk_id}
    ).json()["session"]
    assert progressed["progress"] > 0

    highlight = client.post(
        f"/api/projects/{project['id']}/reading/{document_id}/highlights",
        json={"selected_text": "Scaled dot-product attention", "chunk_id": chunk_id, "note": "Key idea"},
    ).json()["highlight"]
    refreshed = client.get(f"/api/projects/{project['id']}/reading/{document_id}").json()
    assert refreshed["session"]["highlights"][0]["selected_text"] == "Scaled dot-product attention"
    assert client.delete(f"/api/reading-highlights/{highlight['id']}").json()["deleted"] is True

    search = client.get(f"/api/documents/{document_id}/search", params={"q": "softmax"}).json()["results"]
    assert search and "Softmax" in search[0]["content"]

    file_response = client.get(f"/api/documents/{document_id}/file")
    assert file_response.status_code == 200
    assert "text/markdown" in file_response.headers["content-type"]
    assert "Scaled dot-product" in file_response.text


def test_little_tutor_inherits_selection_context(client, conn, monkeypatch):
    from app.services import capabilities, llm

    project = make_project(client, "Little tutor")
    document_id = _upload(client, project["id"], "attention.md", "# Attention\nScaled dot-product attention divides by sqrt(d).")

    captured = {}

    def fake_chat(conn_arg, messages, **kwargs):
        captured["messages"] = messages
        return {"content": "It scales scores so softmax stays stable.", "tool_calls": []}

    monkeypatch.setattr(llm.ollama, "chat", fake_chat)
    result = capabilities.default_capabilities().run(
        conn, project["id"], "immersive_reading",
        {
            "document_id": document_id,
            "page": 3,
            "selection": "Scaled dot-product attention",
            "question": "Explain this simply.",
        },
    )
    assert result["output"]["message"]["content"].startswith("It scales")
    system_text = captured["messages"][0]["content"]
    assert "Scaled dot-product attention" in system_text
    assert "page 3" in system_text
    assert "Immersive reading" in system_text
    session = conn.execute(
        "SELECT context FROM sessions WHERE id = ?", (result["output"]["session_id"],)
    ).fetchone()
    assert str(document_id) in session["context"]
