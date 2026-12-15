from conftest import make_project


def test_upload_chunk_and_search(client):
    project = make_project(client, "Research")
    content = (
        "Chapter 1\nAttention allows a model to weigh relevant tokens. "
        "The softmax normalises scores into a distribution. "
        "Masking prevents the model from seeing future tokens during training."
    ).encode()
    response = client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("attention.md", content, "text/markdown")},
        data={"title": "Attention notes"},
    )
    assert response.status_code == 201, response.text
    documents = client.get(f"/api/projects/{project['id']}/documents").json()["documents"]
    assert len(documents) == 1
    document = documents[0]
    assert document["status"] in {"text_only", "ready"}
    assert document["chunk_count"] >= 1

    search = client.get(f"/api/projects/{project['id']}/library/search", params={"q": "softmax"}).json()
    assert search["results"]
    assert "Attention notes" in search["results"][0]["citation"]

    chunks = client.get(f"/api/documents/{document['id']}/chunks").json()["chunks"]
    assert chunks and "softmax" in chunks[0]["content"]

    assert client.delete(f"/api/documents/{document['id']}").json()["deleted"] is True
    assert client.get(f"/api/projects/{project['id']}/documents").json()["documents"] == []


def test_deleting_a_document_cleans_up_chunk_embeddings(client, conn):
    from app.db import now_iso

    project = make_project(client, "Cleanup")
    uploaded = client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("cleanup.txt", b"Embedding cleanup content.", "text/plain")},
    ).json()["document"]
    chunk = conn.execute("SELECT id FROM chunks WHERE document_id = ?", (uploaded["id"],)).fetchone()
    conn.execute(
        "INSERT INTO embeddings(owner_type, owner_id, project_id, model, dim, vector, created_at) VALUES('chunk',?,?,?,?,?,?)",
        (chunk["id"], project["id"], "fake-model", 2, b"\x00\x00\x00\x00\x00\x00\x80\x3f", now_iso()),
    )
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM embeddings WHERE owner_type='chunk'").fetchone()[0] == 1
    client.delete(f"/api/documents/{uploaded['id']}")
    assert conn.execute("SELECT COUNT(*) FROM embeddings WHERE owner_type='chunk'").fetchone()[0] == 0


def test_unsupported_file_type(client):
    project = make_project(client, "Library")
    response = client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert response.status_code == 400


def test_notes_crud(client):
    project = make_project(client, "Notes")
    note = client.post(
        f"/api/projects/{project['id']}/notes",
        json={"title": "Key idea", "content": "Retrieval beats rereading.", "kind": "study_guide"},
    ).json()["note"]
    notes = client.get(f"/api/projects/{project['id']}/notes").json()["notes"]
    assert notes[0]["title"] == "Key idea"
    assert client.delete(f"/api/notes/{note['id']}").json()["deleted"] is True
    assert client.get(f"/api/projects/{project['id']}/notes").json()["notes"] == []


def test_duplicate_upload_is_detected(client):
    project = make_project(client, "Duplicates")
    payload = b"Exactly the same bytes should not be stored twice."
    first = client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("same.txt", payload, "text/plain")},
    ).json()
    second = client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("same-renamed.txt", payload, "text/plain")},
    ).json()
    assert first["duplicate"] is False
    assert second["duplicate"] is True
    assert second["document"]["id"] == first["document"]["id"]
    assert len(client.get(f"/api/projects/{project['id']}/documents").json()["documents"]) == 1


def test_large_document_is_not_silently_truncated(client):
    project = make_project(client, "Large library")
    line = "Spaced repetition and retrieval practice strengthen durable memory. " * 9 + "\n"
    content = (line * 800).encode()
    assert len(content) > 400_000
    response = client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("big.txt", content, "text/plain")},
    )
    assert response.status_code == 201
    document = client.get(f"/api/projects/{project['id']}/documents").json()["documents"][0]
    assert document["chunk_count"] > 400, document
    assert document["status"] in {"text_only", "partial", "ready"}
    if document["status"] != "ready":
        assert document["error"], "an unindexed document must say why"


def test_reindex_reports_honest_status(client):
    project = make_project(client, "Reindex")
    uploaded = client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("reindex.txt", b"Content that needs a retry.", "text/plain")},
    ).json()["document"]
    result = client.post(f"/api/documents/{uploaded['id']}/reindex").json()["document"]
    assert result["status"] in {"text_only", "partial", "ready"}
    if result["status"] != "ready":
        assert result["error"]
