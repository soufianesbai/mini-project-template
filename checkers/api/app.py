"""Application factory: creates the FastAPI app serving the API routes and the web UI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .routes import create_router
from .sessions import SessionStore


def create_app(store: SessionStore | None = None) -> FastAPI:
    """Build the app. Uses a fresh in-memory session store unless one is given."""
    app = FastAPI(title="English Checkers")
    app.state.store = store if store is not None else SessionStore()
    app.include_router(create_router(app.state.store))
    # Serve the static web UI at "/" (registered after the API routes).
    static_dir = Path(__file__).resolve().parent.parent / "web" / "static"
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")
    return app


app = create_app()
