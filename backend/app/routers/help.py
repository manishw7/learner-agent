"""In-app help: serves the written guides from the local docs directory."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import config

router = APIRouter(prefix="/api", tags=["help"])

GUIDES = {
    "user-guide": ("USER_GUIDE.md", "User guide"),
    "getting-started": ("GETTING_STARTED.md", "Getting started"),
    "ielts": ("IELTS_ACADEMIC_WALKTHROUGH.md", "IELTS Academic walkthrough"),
    "mastery": ("MASTERY_PATH_GUIDE.md", "Mastery Path guide"),
    "deeptutor": ("DEEPTUTOR_ARCHITECTURE_REVIEW.md", "DeepTutor architecture review"),
}


@router.get("/help")
def list_guides() -> dict:
    return {
        "guides": [
            {"slug": slug, "title": title}
            for slug, (_, title) in GUIDES.items()
            if (config.APP_ROOT / "docs" / GUIDES[slug][0]).exists()
        ]
    }


@router.get("/help/{slug}")
def get_guide(slug: str) -> dict:
    entry = GUIDES.get(slug)
    if not entry:
        raise HTTPException(status_code=404, detail="Guide not found")
    filename, title = entry
    path = config.APP_ROOT / "docs" / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Guide has not been written yet")
    return {"slug": slug, "title": title, "markdown": path.read_text(encoding="utf-8")}
