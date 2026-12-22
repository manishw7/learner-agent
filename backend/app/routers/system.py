"""System health, local model status, tool catalog and teaching modes."""
from __future__ import annotations

import platform
import sys

from fastapi import APIRouter

from .. import config
from ..deps import Db
from ..services import ollama, teaching
from ..tools import default_registry

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "app": config.APP_NAME, "version": config.APP_VERSION}


@router.get("/system/status")
def system_status(conn: Db) -> dict:
    model_status = ollama.status(conn)
    return {
        "app": {"name": config.APP_NAME, "version": config.APP_VERSION},
        "ollama": model_status,
        "python": sys.version.split()[0],
        "platform": f"{platform.system()} {platform.machine()}",
        "data_dir": str(config.DATA_DIR),
        "database": str(config.DB_PATH),
        "bind_address": "127.0.0.1",
        "cloud_llm_configured": False,
        "telemetry": False,
    }


@router.get("/tools")
def tools() -> dict:
    registry = default_registry()
    return {
        "tools": [
            {
                "name": spec.name,
                "description": spec.description,
                "permission": spec.permission,
                "exposed_to_model": spec.model_exposed,
            }
            for spec in registry.specs(exposed_only=False)
        ]
    }


@router.get("/teaching/modes")
def modes() -> dict:
    return {"modes": teaching.modes()}
