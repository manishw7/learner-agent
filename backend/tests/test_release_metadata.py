"""Release metadata must come from one source."""


def test_version_is_consistent_everywhere(client):
    from app import config

    assert config.APP_VERSION
    health = client.get("/api/health").json()
    assert health["version"] == config.APP_VERSION
    status = client.get("/api/system/status").json()
    assert status["app"]["version"] == config.APP_VERSION

    backup = client.post("/api/settings/backup").json()["backup"]
    verification = client.get(f"/api/settings/backups/{backup['filename']}/verify").json()
    assert verification["manifest"]["app_version"] == config.APP_VERSION
