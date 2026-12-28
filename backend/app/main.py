"""FastAPI application factory. ``app`` is what uvicorn and Vercel import."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.deps import get_factory
from app.api.middleware import install_error_handlers, install_security_headers
from app.api.v1 import router as v1_router
from app.core.clock import Clock, SystemClock
from app.core.config import Settings, get_settings
from app.schemas.common import ErrorBody


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="SlotZero API",
        version="2.0.0",
        description="Conflict-free doctor appointment scheduling across three time zones.",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.clock = clock or SystemClock()
    app.state.session_factory = None
    hsts = settings.env == "prod"
    install_error_handlers(app, hsts=hsts)
    install_security_headers(app, hsts=hsts)
    # Every API error uses one body shape; declare it so the generated client types match.
    # Descriptions are explicit because Python versions word the standard phrases differently,
    # which would make the generated schema depend on the interpreter.
    errors: dict[int | str, dict[str, Any]] = {
        status: {"model": ErrorBody, "description": description}
        for status, description in {
            401: "Not signed in",
            403: "Not allowed",
            404: "Not found",
            409: "Conflicts with the current state",
            422: "Invalid input",
            429: "Too many requests",
        }.items()
    }
    app.include_router(v1_router, responses=errors)

    @app.get("/api/health", tags=["health"])
    def health(request: Request) -> Any:
        try:
            with get_factory(request)() as session:
                session.execute(text("SELECT 1"))
        except Exception:
            return JSONResponse({"status": "degraded", "database": "error"}, status_code=503)
        return {"status": "ok", "database": "ok"}

    return app


app = create_app()
