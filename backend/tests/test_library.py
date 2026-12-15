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
