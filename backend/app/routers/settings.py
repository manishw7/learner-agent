"""Settings, backups and restoration.

Backups are plain SQLite copies inside the project's data/backups directory.
Restoration verifies integrity first and always creates a safety backup.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from .. import config, db
from ..deps import Db

router = APIRouter(prefix="/api", tags=["settings"])

EDITABLE_KEYS = {
    "chat_model", "embedding_model", "context_window", "temperature",
    "max_tool_iterations", "retrieval_top_k", "embeddings_enabled", "python_sandbox",
}


class SettingsUpdate(BaseModel):
    chat_model: str | None = Field(None, min_length=1, max_length=200)
    embedding_model: str | None = Field(None, min_length=1, max_length=200)
    context_window: int | None = Field(None, ge=1024, le=32768)
    temperature: float | None = Field(None, ge=0, le=1.5)
    max_tool_iterations: int | None = Field(None, ge=1, le=8)
    retrieval_top_k: int | None = Field(None, ge=1, le=12)
    embeddings_enabled: bool | None = None
    python_sandbox: str | None = Field(None, max_length=30)


class RestoreRequest(BaseModel):
    filename: str = Field(..., min_length=5, max_length=200)
    confirm: bool = False


def _backup_path(filename: str) -> Path:
    name = Path(filename).name
    if name != filename or not name.endswith(".db"):
        raise HTTPException(status_code=400, detail="Invalid backup filename")
    path = config.BACKUP_DIR / name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Backup not found")
    return path


def _make_backup(conn: sqlite3.Connection, prefix: str = "learner") -> dict[str, Any]:
    config.ensure_dirs()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"{prefix}-{stamp}.db"
    path = config.BACKUP_DIR / name
    destination = sqlite3.connect(path)
    try:
        conn.backup(destination)
    finally:
        destination.close()
    return {"filename": name, "size": path.stat().st_size, "created_at": datetime.now().isoformat(timespec="seconds")}


def _inspect_backup(path: Path) -> dict[str, Any]:
    try:
        check = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
            has_projects = check.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='projects'"
            ).fetchone()[0]
            version = check.execute("PRAGMA user_version").fetchone()[0]
        finally:
            check.close()
    except sqlite3.Error as exc:
        return {"ok": False, "error": f"Cannot open backup: {exc}"}
    return {
        "ok": integrity == "ok" and bool(has_projects),
        "integrity": integrity,
        "schema_version": version,
        "has_projects_table": bool(has_projects),
    }


@router.get("/settings")
def get_settings(conn: Db) -> dict:
    settings = db.get_settings(conn)
    return {
        "settings": settings,
        "editable_keys": sorted(EDITABLE_KEYS),
        "ollama_url": settings.get("ollama_url", config.DEFAULT_OLLAMA_URL),
        "data_dir": str(config.DATA_DIR),
        "database": str(config.DB_PATH),
        "privacy": {
            "bind_address": "127.0.0.1",
            "cloud_llm": False,
            "telemetry": False,
            "analytics": False,
            "external_fonts_or_cdns": False,
            "data_leaves_machine": False,
        },
    }


@router.put("/settings")
def update_settings(conn: Db, payload: SettingsUpdate) -> dict:
    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        if key not in EDITABLE_KEYS or value is None:
            continue
        db.set_setting(conn, key, ("true" if value else "false") if isinstance(value, bool) else str(value))
    return {"settings": db.get_settings(conn)}


@router.post("/settings/backup")
def create_backup(conn: Db) -> dict:
    return {"backup": _make_backup(conn)}


@router.get("/settings/backups")
def list_backups() -> dict:
    config.ensure_dirs()
    backups = []
    for path in sorted(config.BACKUP_DIR.glob("*.db"), key=lambda item: item.stat().st_mtime, reverse=True):
        stat = path.stat()
        backups.append({
            "filename": path.name,
            "size": stat.st_size,
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
        })
    return {"backups": backups}


@router.get("/settings/backups/{filename}/verify")
def verify_backup(filename: str) -> dict:
    path = _backup_path(filename)
    return {"filename": filename, **_inspect_backup(path)}


@router.post("/settings/restore")
def restore_backup(conn: Db, payload: RestoreRequest) -> dict:
    path = _backup_path(payload.filename)
    report = _inspect_backup(path)
    if not report.get("ok"):
        raise HTTPException(status_code=400, detail=f"Backup failed verification: {report}")
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Restoring replaces current learning data. A safety backup will be made. Pass confirm=true to continue.",
        )
    safety = _make_backup(conn, prefix="pre-restore")
    source = sqlite3.connect(path)
    try:
        source.backup(conn)
    finally:
        source.close()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return {"restored": True, "filename": payload.filename, "safety_backup": safety}
