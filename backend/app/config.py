"""Application configuration.

Everything the app owns lives under the project directory (default: ./data).
No path in this module points at another project on the machine.
"""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "Learner Agent"
APP_VERSION = "1.0.0"

APP_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("LEARNER_DATA_DIR", APP_ROOT / "data")).resolve()
DB_PATH = DATA_DIR / "learner.db"
UPLOAD_DIR = DATA_DIR / "uploads"
BACKUP_DIR = DATA_DIR / "backups"
LOG_DIR = DATA_DIR / "logs"
TMP_DIR = DATA_DIR / "tmp"
FRONTEND_DIST = APP_ROOT / "frontend" / "dist"

DEFAULT_OLLAMA_URL = os.environ.get("LEARNER_OLLAMA_URL", "http://127.0.0.1:11434")
DEFAULT_CHAT_MODEL = os.environ.get("LEARNER_CHAT_MODEL", "qwen3.5:9b")
DEFAULT_EMBED_MODEL = os.environ.get("LEARNER_EMBED_MODEL", "embeddinggemma:latest")
DEFAULT_CONTEXT_WINDOW = int(os.environ.get("LEARNER_CONTEXT_WINDOW", "8192"))

# Resource-conscious defaults for a 16 GB Apple Silicon machine.
MAX_UPLOAD_BYTES = 40 * 1024 * 1024
CHUNK_CHARS = 1200
CHUNK_OVERLAP = 150
SANDBOX_TIMEOUT_SECONDS = 6
SANDBOX_MEMORY_MB = 256


def ensure_dirs() -> None:
    for path in (DATA_DIR, UPLOAD_DIR, BACKUP_DIR, LOG_DIR, TMP_DIR):
        path.mkdir(parents=True, exist_ok=True)
