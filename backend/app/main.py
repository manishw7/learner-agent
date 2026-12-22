"""FastAPI application for Learner Agent (local-first, 127.0.0.1 only)."""
from __future__ import annotations

import sqlite3

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, db
from .errors import NotFoundError
from .routers import (
    books,
    capabilities,
    curriculum,
    dashboard,
    diagnostic,
    flashcards,
    help,
    ielts,
    library,
    mastery,
    memory,
    mistakes,
    practice,
    projects,
    questions,
    reading,
    search,
    settings,
    simulations,
    skills,
    system,
    teaching,
)
from .services import llm, ollama
from .services.library import LibraryError


def create_app() -> FastAPI:
    config.ensure_dirs()
    conn = db.init_db()
    conn.close()

    app = FastAPI(
        title="Learner Agent",
        version=config.APP_VERSION,
        description="A local-first personal AI learning OS. Ollama + Qwen, SQLite, Python orchestration.",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for router in (
        system, projects, dashboard, curriculum, diagnostic, teaching, practice,
        flashcards, mistakes, library, simulations, settings, memory, search,
        mastery, capabilities, questions, books, reading, skills, ielts, help,
    ):
        app.include_router(router.router)

    @app.exception_handler(ollama.OllamaUnavailable)
    async def ollama_unavailable(request: Request, exc: ollama.OllamaUnavailable) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "detail": str(exc),
                "hint": "Start Ollama locally (`ollama serve`) and confirm the configured model is installed (`ollama list`). "
                        "No cloud model will be used as a fallback.",
            },
        )

    @app.exception_handler(ollama.OllamaError)
    async def ollama_error(request: Request, exc: ollama.OllamaError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.exception_handler(llm.LLMError)
    async def llm_error(request: Request, exc: llm.LLMError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.exception_handler(LibraryError)
    async def library_error(request: Request, exc: LibraryError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(NotFoundError)
    async def not_found_error(request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def value_error(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(sqlite3.IntegrityError)
    async def integrity_error(request: Request, exc: sqlite3.IntegrityError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": f"Database constraint: {exc}"})

    if config.FRONTEND_DIST.exists():
        assets = config.FRONTEND_DIST / "assets"
        if assets.exists():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        root = config.FRONTEND_DIST.resolve()
        candidate = (root / full_path).resolve()
        if full_path and candidate.is_file() and (candidate == root or root in candidate.parents):
            return FileResponse(candidate)
        index = root / "index.html"
        if index.exists():
            return FileResponse(index)
        return JSONResponse({
            "app": "Learner Agent",
            "message": "The API is running. The frontend has not been built yet; run ./start.sh.",
            "docs": "/api/docs",
        })

    return app


app = create_app()
