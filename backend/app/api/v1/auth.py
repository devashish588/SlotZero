from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Request, Response, status

from app.api.deps import (
    SESSION_COOKIE,
    ClockDep,
    CsrfUser,
    CurrentUser,
    Factory,
    SettingsDep,
    client_ip,
    enforce_rate_limit,
    ensure_under_limit,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.db.engine import unit_of_work
from app.db.models import User
from app.schemas.auth import LoginRequest, MeResponse, RegisterRequest, TimezoneRequest, UserOut
from app.services import auth
from app.services.auth import AuthUser

router = APIRouter(tags=["auth"])

LOGIN_WINDOW = timedelta(minutes=15)


def me_response(user: User | AuthUser, csrf: str) -> MeResponse:
    return MeResponse(
        user=UserOut(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=user.role,
            timezone=user.timezone,
            is_demo=user.sandbox_id is not None,
        ),
        csrf_token=csrf,
    )


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    factory: Factory,
    clock: ClockDep,
    settings: SettingsDep,
) -> MeResponse:
    enforce_rate_limit(
        factory, clock, key=f"register:{client_ip(request)}", limit=5, window=timedelta(hours=1)
    )
    with unit_of_work(factory) as db:
        user = auth.register_patient(
            db,
            full_name=body.full_name,
            email=body.email,
            password=body.password,
            timezone=body.timezone,
            now=clock.now(),
        )
        db.flush()
        token, csrf = auth.create_session(
            db, user_id=user.id, now=clock.now(), days=settings.session_days
        )
        result = me_response(user, csrf)
    set_session_cookie(response, token, settings)
    return result


@router.post("/auth/login")
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    factory: Factory,
    clock: ClockDep,
    settings: SettingsDep,
) -> MeResponse:
    ip, email = client_ip(request), auth.normalize_email(body.email)
    failures_key = f"login-failed:{ip}:{email}"
    # Every attempt counts toward the per-IP flood limit; only failures lock an account.
    enforce_rate_limit(factory, clock, key=f"login:{ip}", limit=30, window=LOGIN_WINDOW)
    ensure_under_limit(factory, clock, key=failures_key, limit=10, window=LOGIN_WINDOW)
    with unit_of_work(factory) as db:
        user = auth.authenticate(db, email=body.email, password=body.password)
    if user is None:
        enforce_rate_limit(factory, clock, key=failures_key, limit=10, window=LOGIN_WINDOW)
        raise AppError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
    with unit_of_work(factory) as db:
        token, csrf = auth.create_session(
            db, user_id=user.id, now=clock.now(), days=settings.session_days
        )
        result = me_response(user, csrf)
    set_session_cookie(response, token, settings)
    return result


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, user: CsrfUser, factory: Factory) -> Response:
    token = request.cookies.get(SESSION_COOKIE, "")
    with unit_of_work(factory) as db:
        auth.delete_session(db, token=token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/auth/me")
def me(user: CurrentUser) -> MeResponse:
    return me_response(user, user.csrf_token)


@router.patch("/me")
def update_me(body: TimezoneRequest, user: CsrfUser, factory: Factory) -> MeResponse:
    if user.role == "doctor":
        # A doctor's hours are wall-clock times, so their zone changes only with the schedule
        # check that protects existing bookings.
        raise AppError(
            409, "USE_DOCTOR_SETTINGS", "Change your time zone together with your working hours."
        )
    with unit_of_work(factory) as db:
        auth.set_timezone(db, user_id=user.id, zone=body.timezone)
    return me_response(
        AuthUser(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=user.role,
            timezone=body.timezone,
            sandbox_id=user.sandbox_id,
            csrf_token=user.csrf_token,
        ),
        user.csrf_token,
    )
