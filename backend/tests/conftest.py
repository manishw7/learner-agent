"""Shared test fixtures.

Tests always use a throwaway data directory and an unreachable Ollama URL, so
they are deterministic and never touch the learner's real database or models.
"""
from __future__ import annotations

import os
import tempfile

os.environ.setdefault("LEARNER_DATA_DIR", tempfile.mkdtemp(prefix="learner-tests-"))
os.environ.setdefault("LEARNER_OLLAMA_URL", "http://127.0.0.1:9")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import config, db  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "learner.db")
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(config, "BACKUP_DIR", tmp_path / "backups")
    monkeypatch.setattr(config, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(config, "TMP_DIR", tmp_path / "tmp")
    config.ensure_dirs()
    conn = db.init_db()
    conn.close()
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def conn(client):
    connection = db.connect()
    try:
        yield connection
    finally:
        connection.close()


def make_project(client, name="Test project", **overrides):
    payload = {"name": name, "objective": f"Learn {name}", **overrides}
    response = client.post("/api/projects", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["project"]
