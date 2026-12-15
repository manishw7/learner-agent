"""Settings, complete backups and restoration.

A backup is a single zip archive containing:
  manifest.json  - version, timestamp, schema version, counts, sha256 checksums
  learner.db     - consistent SQLite online-backup snapshot (WAL safe)
  uploads/...    - the learner's original uploaded documents

Restoration validates archive paths, checksums and database integrity before
touching live data, requires confirmation, and always writes a safety backup of
the current state first.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import stat
import tempfile
import uuid
import zipfile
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
    "reasoning_mode", "backup_retention",
}

BACKUP_FORMAT = "learner-agent-backup"
BACKUP_VERSION = 2
APP_VERSION = "0.1.0"
MAX_ARCHIVE_FILES = 5000
MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB uncompressed
COUNTED_TABLES = ("projects", "documents", "notes", "flashcards", "memories", "sessions", "mistakes")
REQUIRED_TABLES = {"projects", "documents", "chunks", "memories", "settings"}


class SettingsUpdate(BaseModel):
    chat_model: str | None = Field(None, min_length=1, max_length=200)
    embedding_model: str | None = Field(None, min_length=1, max_length=200)
    context_window: int | None = Field(None, ge=1024, le=32768)
    temperature: float | None = Field(None, ge=0, le=1.5)
    max_tool_iterations: int | None = Field(None, ge=1, le=8)
    retrieval_top_k: int | None = Field(None, ge=1, le=12)
    embeddings_enabled: bool | None = None
    python_sandbox: str | None = Field(None, max_length=30)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")
    backup_retention: int | None = Field(None, ge=1, le=100)


class RestoreRequest(BaseModel):
    filename: str = Field(..., min_length=5, max_length=200)
    confirm: bool = False


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _backup_path(filename: str) -> Path:
    name = Path(filename).name
    if name != filename or not (name.endswith(".zip") or name.endswith(".db")):
        raise HTTPException(status_code=400, detail="Invalid backup filename")
    path = config.BACKUP_DIR / name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Backup not found")
    return path


def _db_snapshot(conn: sqlite3.Connection, destination: Path) -> None:
    target = sqlite3.connect(destination)
    try:
        conn.backup(target)
    finally:
        target.close()


def _snapshot_counts(db_file: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    source = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
    try:
        tables = {row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in COUNTED_TABLES:
            if table in tables:
                counts[table] = int(source.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    finally:
        source.close()
    return counts


def _copy_uploads(destination: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    if not config.UPLOAD_DIR.exists():
        return entries
    for source in sorted(config.UPLOAD_DIR.rglob("*")):
        if source.is_symlink() or not source.is_file():
            continue
        relative = source.relative_to(config.UPLOAD_DIR)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        entries.append({
            "path": f"uploads/{relative.as_posix()}",
            "sha256": _sha256(target),
            "size": target.stat().st_size,
        })
    return entries


def _make_backup(conn: sqlite3.Connection, prefix: str = "learner") -> dict[str, Any]:
    config.ensure_dirs()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]
    name = f"{prefix}-{stamp}-{uuid.uuid4().hex[:6]}.zip"
    final_path = config.BACKUP_DIR / name
    partial_path = config.BACKUP_DIR / f".{name}.part"

    with tempfile.TemporaryDirectory(dir=config.TMP_DIR, prefix="backup-") as temp:
        work = Path(temp)
        db_snapshot = work / "learner.db"
        _db_snapshot(conn, db_snapshot)
        snapshot = sqlite3.connect(f"file:{db_snapshot}?mode=ro", uri=True)
        try:
            schema_version = snapshot.execute("PRAGMA user_version").fetchone()[0]
        finally:
            snapshot.close()
        uploads = _copy_uploads(work / "uploads")
        manifest = {
            "format": BACKUP_FORMAT,
            "version": BACKUP_VERSION,
            "app_version": APP_VERSION,
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "schema_version": schema_version,
            "database": {"path": "learner.db", "sha256": _sha256(db_snapshot), "size": db_snapshot.stat().st_size},
            "uploads": uploads,
            "counts": _snapshot_counts(db_snapshot),
            "notes": "Excludes virtualenvs, frontend builds and model weights; those are reproducible.",
        }
        manifest_path = work / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        with zipfile.ZipFile(partial_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(manifest_path, "manifest.json")
            archive.write(db_snapshot, "learner.db")
            for entry in uploads:
                archive.write(work / entry["path"], entry["path"])
    os.replace(partial_path, final_path)
    os.chmod(final_path, 0o600)

    removed = _rotate_backups(conn)
    return {
        "filename": name,
        "size": final_path.stat().st_size,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "sha256": _sha256(final_path),
        "documents": len(uploads),
        "uploads_bytes": sum(entry["size"] for entry in uploads),
        "counts": manifest["counts"],
        "rotated_out": removed,
    }


def _rotate_backups(conn: sqlite3.Connection, keep: int | None = None) -> list[str]:
    if keep is None:
        try:
            keep = int(db.get_setting(conn, "backup_retention", "10") or 10)
        except (sqlite3.Error, ValueError):
            keep = 10
    keep = max(1, keep)
    removable = sorted(
        config.BACKUP_DIR.glob("learner-*.zip"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )[keep:]
    removed = []
    for path in removable:
        try:
            path.unlink()
            removed.append(path.name)
        except OSError:
            pass
    return removed


def _validate_member(info: zipfile.ZipInfo) -> None:
    name = info.filename
    parts = Path(name).parts
    if name.startswith("/") or ".." in parts or "\\" in name or (parts and parts[0].endswith(":")):
        raise HTTPException(status_code=400, detail=f"Unsafe path in archive: {name[:120]}")
    mode = (info.external_attr >> 16) & 0o170000
    if mode == stat.S_IFLNK:
        raise HTTPException(status_code=400, detail=f"Archive contains a symbolic link: {name[:120]}")


def _inspect_zip(path: Path) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ARCHIVE_FILES:
                return {"ok": False, "error": "Archive contains too many files"}
            total = sum(info.file_size for info in infos)
            if total > MAX_ARCHIVE_BYTES:
                return {"ok": False, "error": "Archive is unreasonably large when uncompressed"}
            for info in infos:
                _validate_member(info)
            names = {info.filename for info in infos}
            if "manifest.json" not in names or "learner.db" not in names:
                return {"ok": False, "error": "Archive is missing manifest.json or learner.db"}
            manifest = json.loads(archive.read("manifest.json"))
            if manifest.get("format") != BACKUP_FORMAT:
                return {"ok": False, "error": "Not a Learner Agent backup"}
            if int(manifest.get("version", 0)) > BACKUP_VERSION:
                return {"ok": False, "error": "Backup was made by a newer version of the app"}
            expected = {"learner.db": manifest.get("database", {}).get("sha256")}
            for entry in manifest.get("uploads", []):
                expected[entry["path"]] = entry["sha256"]
            missing = [name for name in expected if name not in names]
            if missing:
                return {"ok": False, "error": f"Archive is missing {len(missing)} file(s) listed in the manifest"}
            for name, checksum in expected.items():
                digest = hashlib.sha256()
                with archive.open(name) as handle:
                    for block in iter(lambda: handle.read(1024 * 1024), b""):
                        digest.update(block)
                if digest.hexdigest() != checksum:
                    return {"ok": False, "error": f"Checksum mismatch for {name}"}
            extra = names - set(expected) - {"manifest.json"}
            if extra:
                return {"ok": False, "error": f"Archive contains unexpected files: {sorted(extra)[:3]}"}
    except (zipfile.BadZipFile, json.JSONDecodeError, KeyError, OSError) as exc:
        return {"ok": False, "error": f"Cannot read archive: {exc}"}

    with tempfile.TemporaryDirectory(dir=config.TMP_DIR, prefix="verify-") as temp:
        db_file = Path(temp) / "learner.db"
        with zipfile.ZipFile(path) as archive, archive.open("learner.db") as source, db_file.open("wb") as target:
            shutil.copyfileobj(source, target)
        try:
            check = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
            try:
                integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
                version = check.execute("PRAGMA user_version").fetchone()[0]
                tables = {row[0] for row in check.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            finally:
                check.close()
        except sqlite3.Error as exc:
            return {"ok": False, "error": f"Cannot open the database inside the archive: {exc}"}
    missing_tables = sorted(REQUIRED_TABLES - tables)
    return {
        "ok": integrity == "ok" and not missing_tables,
        "integrity": integrity,
        "schema_version": version,
        "missing_tables": missing_tables,
        "manifest": manifest,
        "uploads": len(manifest.get("uploads", [])),
        "created_at": manifest.get("created_at"),
        "counts": manifest.get("counts", {}),
        "format": "archive",
    }


def _inspect_legacy_db(path: Path) -> dict[str, Any]:
    try:
        check = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
            version = check.execute("PRAGMA user_version").fetchone()[0]
            has_projects = check.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='projects'"
            ).fetchone()[0]
        finally:
            check.close()
    except sqlite3.Error as exc:
        return {"ok": False, "error": f"Cannot open backup: {exc}"}
    return {
        "ok": integrity == "ok" and bool(has_projects),
        "integrity": integrity,
        "schema_version": version,
        "has_projects_table": bool(has_projects),
        "format": "legacy-db",
        "uploads": 0,
    }


def _inspect_backup(path: Path) -> dict[str, Any]:
    if path.suffix == ".db":
        return _inspect_legacy_db(path)
    return _inspect_zip(path)


def _latest_schema_version() -> int:
    versions = []
    for migration in (Path(__file__).resolve().parents[1] / "migrations").glob("*.sql"):
        try:
            versions.append(int(migration.name.split("_", 1)[0]))
        except ValueError:
            continue
    return max(versions, default=0)


def _restore_uploads(staged: Path) -> dict[str, Any]:
    config.ensure_dirs()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    previous = config.UPLOAD_DIR.parent / f"uploads.replaced-{stamp}"
    had_previous = config.UPLOAD_DIR.exists()
    if had_previous:
        config.UPLOAD_DIR.rename(previous)
    try:
        if staged.exists():
            shutil.copytree(staged, config.UPLOAD_DIR)
        else:
            config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    except Exception:
        if had_previous and previous.exists():
            shutil.rmtree(config.UPLOAD_DIR, ignore_errors=True)
            previous.rename(config.UPLOAD_DIR)
        raise
    if had_previous:
        shutil.rmtree(previous, ignore_errors=True)
    return {"uploads_restored": True}


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #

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
    for path in sorted(config.BACKUP_DIR.glob("*"), key=lambda item: item.stat().st_mtime, reverse=True):
        if not path.is_file() or not (path.suffix == ".zip" or path.suffix == ".db"):
            continue
        stat_info = path.stat()
        backups.append({
            "filename": path.name,
            "size": stat_info.st_size,
            "modified": datetime.fromtimestamp(stat_info.st_mtime).isoformat(timespec="seconds"),
            "format": "archive" if path.suffix == ".zip" else "legacy-db",
        })
    return {"backups": backups}


@router.get("/settings/backups/{filename}/verify")
def verify_backup(filename: str) -> dict:
    path = _backup_path(filename)
    return {"filename": filename, **_inspect_backup(path)}


@router.delete("/settings/backups/{filename}")
def delete_backup(filename: str, confirm: bool = False) -> dict:
    path = _backup_path(filename)
    if not confirm:
        raise HTTPException(status_code=400, detail="Deleting a backup cannot be undone. Pass confirm=true.")
    path.unlink()
    return {"deleted": True, "filename": filename}


@router.post("/settings/restore")
def restore_backup(conn: Db, payload: RestoreRequest) -> dict:
    path = _backup_path(payload.filename)
    report = _inspect_backup(path)
    if not report.get("ok"):
        raise HTTPException(status_code=400, detail=f"Backup failed verification: {report.get('error') or report}")
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail=(
                "Restoring replaces current learning data and uploaded documents. "
                "A safety backup is made first. Pass confirm=true to continue."
            ),
        )
    if int(report.get("schema_version") or 0) > _latest_schema_version():
        raise HTTPException(
            status_code=400,
            detail="This backup was made by a newer schema version than this application supports.",
        )

    safety = _make_backup(conn, prefix="pre-restore")
    uploads_report: dict[str, Any] = {"uploads_restored": False}
    if path.suffix == ".zip":
        with tempfile.TemporaryDirectory(dir=config.TMP_DIR, prefix="restore-") as temp:
            work = Path(temp)
            with zipfile.ZipFile(path) as archive:
                for info in archive.infolist():
                    _validate_member(info)
                archive.extractall(work)
            expected_db_hash = (report.get("manifest") or {}).get("database", {}).get("sha256")
            if expected_db_hash and _sha256(work / "learner.db") != expected_db_hash:
                raise HTTPException(status_code=400, detail="Database checksum changed between verification and restore.")
            source = sqlite3.connect(work / "learner.db")
            try:
                source.backup(conn)
            finally:
                source.close()
            uploads_report = _restore_uploads(work / "uploads")
    else:
        source = sqlite3.connect(path)
        try:
            source.backup(conn)
        finally:
            source.close()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.migrate(conn)
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise HTTPException(
            status_code=500,
            detail=f"Restored database failed its integrity check ({integrity}). "
                   f"A safety backup exists: {safety['filename']}",
        )
    restored_uploads = None
    upload_warning = None
    if path.suffix == ".zip":
        restored_uploads = sum(1 for item in config.UPLOAD_DIR.rglob("*") if item.is_file())
        expected_uploads = len((report.get("manifest") or {}).get("uploads", []))
        if restored_uploads != expected_uploads:
            upload_warning = f"Expected {expected_uploads} uploaded files, found {restored_uploads} after restore."
    return {
        "restored": True,
        "filename": payload.filename,
        "safety_backup": safety,
        "manifest": report.get("manifest"),
        "integrity": integrity,
        "uploads_restored_count": restored_uploads,
        "upload_warning": upload_warning,
        **uploads_report,
    }
