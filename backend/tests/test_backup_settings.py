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

    make_project(client, "Lose me")
    assert len(client.get("/api/projects").json()["projects"]) == 2

    refused = client.post("/api/settings/restore", json={"filename": backup["filename"]})
    assert refused.status_code == 400

    restored = client.post("/api/settings/restore", json={"filename": backup["filename"], "confirm": True}).json()
    assert restored["restored"] is True
    projects = client.get("/api/projects").json()["projects"]
    assert [project["name"] for project in projects] == ["Keep me"]
    assert restored["safety_backup"]["filename"].startswith("pre-restore-")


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
