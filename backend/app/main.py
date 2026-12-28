"""FastAPI application factory. ``app`` is what uvicorn and Vercel import."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.deps import Factory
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
    install_error_handlers(app)
    install_security_headers(app, hsts=settings.env == "prod")
    # Every API error uses one body shape; declare it so the generated client types match.
    errors: dict[int | str, dict[str, Any]] = {
        status: {"model": ErrorBody} for status in (401, 403, 404, 409, 422, 429)
    }
    app.include_router(v1_router, responses=errors)

    @app.get("/api/health", tags=["health"])
    def health(factory: Factory) -> Any:
        try:
            with factory() as session:
                session.execute(text("SELECT 1"))
        except Exception:
            return JSONResponse({"status": "degraded", "database": "error"}, status_code=503)
        return {"status": "ok", "database": "ok"}

    return app


app = create_app()
