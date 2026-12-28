"""Request-scoped dependencies: clock, sessions, the signed-in user, roles, CSRF, rate limits."""

from __future__ import annotations

import hmac
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import Clock
from app.core.config import Settings
from app.core.errors import AppError
from app.db.engine import make_engine, make_sessionmaker
from app.services import auth, rate_limit
from app.services.auth import AuthUser

SESSION_COOKIE = "slotzero_session"


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_clock(request: Request) -> Clock:
    clock: Clock = request.app.state.clock
    return clock


def get_factory(request: Request) -> sessionmaker[Session]:
    state = request.app.state
    if getattr(state, "session_factory", None) is None:  # built lazily on first request
        state.engine = make_engine(state.settings)
        state.session_factory = make_sessionmaker(state.engine)
    factory: sessionmaker[Session] = state.session_factory
    return factory


Factory = Annotated[sessionmaker[Session], Depends(get_factory)]
ClockDep = Annotated[Clock, Depends(get_clock)]
SettingsDep = Annotated[Settings, Depends(get_settings_dep)]


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(
    factory: sessionmaker[Session],
    clock: Clock,
    *,
    key: str,
    limit: int,
    window: timedelta,
    message: str = rate_limit.TOO_MANY,
) -> None:
    """Count a hit in its own transaction, committed even when the limit is exceeded."""
    session = factory()
    try:
        rate_limit.hit(
            session, key=key, limit=limit, window=window, now=clock.now(), message=message
        )
    finally:
        session.commit()
        session.close()


def ensure_under_limit(
    factory: sessionmaker[Session], clock: Clock, *, key: str, limit: int, window: timedelta
) -> None:
    """Refuse when a failure counter already reached its limit; counts nothing."""
    with factory() as session:
        rate_limit.check(session, key=key, limit=limit, window=window, now=clock.now())


def current_user(request: Request, factory: Factory, clock: ClockDep) -> AuthUser:
    token = request.cookies.get(SESSION_COOKIE)
    user = None
    if token:
        with factory() as session:
            user = auth.user_for_token(session, token=token, now=clock.now())
    if user is None:
        raise AppError(401, "UNAUTHENTICATED", "Please sign in to continue.")
    return user


CurrentUser = Annotated[AuthUser, Depends(current_user)]


def csrf_user(request: Request, user: CurrentUser) -> AuthUser:
    submitted = request.headers.get("x-csrf-token", "")
    if not submitted or not hmac.compare_digest(submitted, user.csrf_token):
        raise AppError(
            403,
            "CSRF_INVALID",
            "Your session token is missing or out of date. Refresh the page and try again.",
        )
    return user


CsrfUser = Annotated[AuthUser, Depends(csrf_user)]


def _role_error(label: str) -> AppError:
    return AppError(403, "FORBIDDEN", f"This is only available to {label}.")


def patient_user(user: CurrentUser) -> AuthUser:
    if user.role != "patient":
        raise _role_error("patients")
    return user


def doctor_user(user: CurrentUser) -> AuthUser:
    if user.role != "doctor":
        raise _role_error("doctors")
    return user


def patient_csrf_user(user: CsrfUser) -> AuthUser:
    return patient_user(user)


def doctor_csrf_user(user: CsrfUser) -> AuthUser:
    return doctor_user(user)


PatientUser = Annotated[AuthUser, Depends(patient_user)]
DoctorUser = Annotated[AuthUser, Depends(doctor_user)]
PatientWriter = Annotated[AuthUser, Depends(patient_csrf_user)]
DoctorWriter = Annotated[AuthUser, Depends(doctor_csrf_user)]
