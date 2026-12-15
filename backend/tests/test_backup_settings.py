import shutil
import zipfile
from pathlib import Path

from conftest import make_project


def test_backup_restore_roundtrip(client):
    first = make_project(client, "Keep me")
    backup = client.post("/api/settings/backup").json()["backup"]
    assert backup["size"] > 0

    listings = client.get("/api/settings/backups").json()["backups"]
    assert any(item["filename"] == backup["filename"] for item in listings)

    verification = client.get(f"/api/settings/backups/{backup['filename']}/verify").json()
    assert verification["ok"] is True
    assert verification["integrity"] == "ok"
    assert verification["manifest"]["version"] == 2

    make_project(client, "Lose me")
    assert len(client.get("/api/projects").json()["projects"]) == 2

    refused = client.post("/api/settings/restore", json={"filename": backup["filename"]})
    assert refused.status_code == 400

    restored = client.post("/api/settings/restore", json={"filename": backup["filename"], "confirm": True}).json()
    assert restored["restored"] is True
    projects = client.get("/api/projects").json()["projects"]
    assert [project["name"] for project in projects] == ["Keep me"]
    assert restored["safety_backup"]["filename"].startswith("pre-restore-")


def test_full_backup_includes_uploads_and_notes_then_restores(client, conn):
    project = make_project(client, "With documents")
    upload = client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("notes.txt", b"Dative case notes that must survive a restore.", "text/plain")},
    )
    assert upload.status_code == 201, upload.text
    document_id = upload.json()["document"]["id"]
    note = client.post(
        f"/api/projects/{project['id']}/notes",
        json={"title": "Kept note", "content": "Remember me after restore"},
    ).json()["note"]

    backup = client.post("/api/settings/backup").json()["backup"]
    assert backup["documents"] == 1
    assert backup["uploads_bytes"] > 0
    assert backup["counts"]["documents"] == 1

    verification = client.get(f"/api/settings/backups/{backup['filename']}/verify").json()
    assert verification["ok"] is True
    assert len(verification["manifest"]["uploads"]) == 1
    assert verification["manifest"]["database"]["sha256"]

    stored_path = conn.execute("SELECT stored_path FROM documents WHERE id = ?", (document_id,)).fetchone()["stored_path"]
    from app import config
    from app.services.library import stored_document_path

    assert stored_document_path(stored_path).exists()

    assert client.delete(f"/api/documents/{document_id}").json()["deleted"] is True
    assert client.delete(f"/api/notes/{note['id']}").json()["deleted"] is True
    assert client.get(f"/api/projects/{project['id']}/documents").json()["documents"] == []

    restored = client.post("/api/settings/restore", json={"filename": backup["filename"], "confirm": True}).json()
    assert restored["restored"] is True
    assert restored["uploads_restored"] is True
    assert restored["integrity"] == "ok"
    assert restored["uploads_restored_count"] == 1
    assert restored["upload_warning"] is None

    documents = client.get(f"/api/projects/{project['id']}/documents").json()["documents"]
    assert [doc["id"] for doc in documents] == [document_id]
    notes = client.get(f"/api/projects/{project['id']}/notes").json()["notes"]
    assert notes[0]["title"] == "Kept note"
    restored_path = conn.execute("SELECT stored_path FROM documents WHERE id = ?", (document_id,)).fetchone()["stored_path"]
    assert stored_document_path(restored_path).exists()
    chunks = client.get(f"/api/documents/{document_id}/chunks").json()["chunks"]
    assert chunks and "Dative" in chunks[0]["content"]


def test_restore_rejects_path_traversal_archive(client, tmp_path):
    from app import config

    evil = config.BACKUP_DIR / "evil.zip"
    with zipfile.ZipFile(evil, "w") as archive:
        archive.writestr("manifest.json", "{}")
        archive.writestr("learner.db", b"not a database")
        archive.writestr("../escape.txt", "should never be written")
    response = client.post("/api/settings/restore", json={"filename": "evil.zip", "confirm": True})
    assert response.status_code == 400
    assert not (tmp_path.parent / "escape.txt").exists()
    assert not (config.DATA_DIR / "escape.txt").exists()


def test_restore_rejects_tampered_archive(client):
    from app import config

    backup = client.post("/api/settings/backup").json()["backup"]
    path = config.BACKUP_DIR / backup["filename"]
    with zipfile.ZipFile(path) as archive:
        contents = {name: archive.read(name) for name in archive.namelist()}
    contents["learner.db"] = contents["learner.db"] + b"tampered"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in contents.items():
            archive.writestr(name, payload)

    verification = client.get(f"/api/settings/backups/{backup['filename']}/verify").json()
    assert verification["ok"] is False
    assert "Checksum" in verification["error"]
    response = client.post("/api/settings/restore", json={"filename": backup["filename"], "confirm": True})
    assert response.status_code == 400


def test_backup_rotation_keeps_latest(client):
    client.put("/api/settings", json={"backup_retention": 2})
    for _ in range(3):
        assert client.post("/api/settings/backup").status_code == 200
    backups = [
        item for item in client.get("/api/settings/backups").json()["backups"]
        if item["filename"].startswith("learner-")
    ]
    assert len(backups) == 2


def test_backup_can_be_deleted_with_confirmation(client):
    backup = client.post("/api/settings/backup").json()["backup"]
    assert client.delete(f"/api/settings/backups/{backup['filename']}").status_code == 400
    assert client.delete(f"/api/settings/backups/{backup['filename']}", params={"confirm": True}).json()["deleted"] is True
    assert client.get(f"/api/settings/backups/{backup['filename']}/verify").status_code == 404


def test_legacy_db_backup_still_verifies(client):
    from app import config

    legacy = config.BACKUP_DIR / "legacy.db"
    shutil.copyfile(config.DB_PATH, legacy)
    verification = client.get("/api/settings/backups/legacy.db/verify").json()
    assert verification["ok"] is True
    assert verification["format"] == "legacy-db"


def test_backup_filename_traversal_rejected(client):
    response = client.get("/api/settings/backups/..%2F..%2Fetc%2Fpasswd.db/verify")
    assert response.status_code in {400, 404}
    response = client.post("/api/settings/restore", json={"filename": "../../secret.db", "confirm": True})
    assert response.status_code in {400, 404}


def test_settings_update_and_privacy(client):
    settings = client.get("/api/settings").json()
    assert settings["privacy"]["bind_address"] == "127.0.0.1"
    assert settings["privacy"]["cloud_llm"] is False
    updated = client.put("/api/settings", json={"context_window": 4096, "temperature": 0.4}).json()["settings"]
    assert updated["context_window"] == "4096"
    assert client.put("/api/settings", json={"context_window": 50}).status_code == 422
    assert client.put("/api/settings", json={"reasoning_mode": "medium"}).status_code == 422
    assert client.put("/api/settings", json={"reasoning_mode": "deep"}).json()["settings"]["reasoning_mode"] == "deep"
