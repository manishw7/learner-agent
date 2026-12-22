"""Uploaded files must never be served with an executable content type."""
from pathlib import Path

from conftest import make_project

FIXTURES = Path(__file__).parent / "fixtures"


def _upload(client, project_id, name, content, mime="application/octet-stream"):
    response = client.post(
        f"/api/projects/{project_id}/documents",
        files={"file": (name, content, mime)},
    )
    assert response.status_code == 201, response.text
    return response.json()["document"]["id"]


def test_html_is_served_as_plain_text_attachment(client):
    project = make_project(client, "File safety")
    document_id = _upload(client, project["id"], "evil.html", b"<script>alert(1)</script><h1>x</h1>", "text/html")
    response = client.get(f"/api/documents/{document_id}/file")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "attachment" in response.headers["content-disposition"]
    assert "<script>" in response.text


def test_markdown_and_csv_are_not_served_as_rich_documents(client):
    project = make_project(client, "File safety 2")
    for name, content in [("notes.md", b"# Heading\n<script>x</script>"), ("rows.csv", b"a,b\n1,2")]:
        document_id = _upload(client, project["id"], name, content, "text/plain")
        response = client.get(f"/api/documents/{document_id}/file")
        assert response.headers["content-type"].startswith("text/plain"), name


def test_pdf_is_served_inline(client):
    project = make_project(client, "PDF serving")
    document_id = _upload(client, project["id"], "sample.pdf", (FIXTURES / "sample.pdf").read_bytes(), "application/pdf")
    response = client.get(f"/api/documents/{document_id}/file")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert "inline" in response.headers["content-disposition"]


def test_audio_is_stored_for_playback(client):
    project = make_project(client, "Audio serving")
    document_id = _upload(client, project["id"], "clip.mp3", b"ID3fake-audio-bytes", "audio/mpeg")
    documents = client.get(f"/api/projects/{project['id']}/documents").json()["documents"]
    assert documents[0]["status"] == "media"
    response = client.get(f"/api/documents/{document_id}/file")
    assert response.headers["content-type"] == "audio/mpeg"
    assert "inline" in response.headers["content-disposition"]
