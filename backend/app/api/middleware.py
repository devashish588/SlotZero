"""Security headers and the standard JSON error body."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError
from app.schemas.common import ConflictOut, ErrorBody, ErrorDetail

API_CSP = "default-src 'self'; frame-ancestors 'none'; base-uri 'self'"


def error_body(code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message}}


def _secure(response: Response, path: str, *, hsts: bool) -> Response:
    if not path.startswith("/api/docs"):
        response.headers["Content-Security-Policy"] = API_CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if hsts:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    if path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def install_security_headers(app: FastAPI, *, hsts: bool) -> None:
    @app.middleware("http")
    async def _headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        return _secure(await call_next(request), request.url.path, hsts=hsts)


def _validation_message(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "The request is invalid."
    first = errors[0]
    if first.get("type") == "json_invalid":
        return "The request body isn't valid JSON."
    loc = [str(part) for part in first.get("loc", ()) if part not in ("body", "query", "path")]
    field = loc[-1] if loc else "request"
    reason = str(first.get("msg", "is invalid")).removeprefix("Value error, ")
    return f"{field}: {reason}"


_STATUS_CODES = {
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
}


def install_error_handlers(app: FastAPI, *, hsts: bool) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        conflicts = [ConflictOut(**vars(c)) for c in exc.conflicts] if exc.conflicts else None
        body = ErrorBody(error=ErrorDetail(code=exc.code, message=exc.message, conflicts=conflicts))
        return JSONResponse(body.model_dump(mode="json", exclude_none=True), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            error_body("VALIDATION_ERROR", _validation_message(exc)), status_code=422
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, "HTTP_ERROR")
        message = "Not found." if exc.status_code == 404 else str(exc.detail)
        return JSONResponse(error_body(code, message), status_code=exc.status_code)

    @app.exception_handler(OperationalError)
    async def _busy(_: Request, exc: OperationalError) -> JSONResponse:
        # 55P03: a lock took too long. 40P01: Postgres broke a deadlock. Both are safe to retry.
        if getattr(exc.orig, "sqlstate", None) in ("55P03", "40P01"):
            body = error_body("BUSY", "This calendar is busy. Please try again.")
            return JSONResponse(body, status_code=503)
        raise exc  # anything else is a real failure: log it and answer 500 below

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, _: Exception) -> Response:
        # Runs outside the headers middleware, so it adds them itself.
        body = error_body("INTERNAL_ERROR", "Something went wrong. Please try again.")
        return _secure(JSONResponse(body, status_code=500), request.url.path, hsts=hsts)
