from __future__ import annotations

import logging
from datetime import timedelta

from fastapi import APIRouter, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import (
    ClockDep,
    CsrfUser,
    Factory,
    SettingsDep,
    client_ip,
    enforce_rate_limit,
)
from app.api.v1.auth import me_response, set_session_cookie
from app.db.engine import unit_of_work
from app.schemas.auth import MeResponse
from app.schemas.demo import DemoSessionRequest, RaceAttempt, RaceRequest, RaceResponse
from app.services import auth, race, sandbox

log = logging.getLogger(__name__)
router = APIRouter(prefix="/demo", tags=["demo"])
SANDBOX_COOKIE = "slotzero_sandbox"
HOUR = timedelta(hours=1)


@router.post("/sessions")
def enter(
    body: DemoSessionRequest,
    request: Request,
    response: Response,
    factory: Factory,
    clock: ClockDep,
    settings: SettingsDep,
) -> MeResponse:
    """Sign in as a demo person, in this visitor's own sandbox."""
    now = clock.now()
    token = request.cookies.get(SANDBOX_COOKIE)
    with factory() as db:
        mine = sandbox.find(db, token=token, now=now)
    if mine is None:
        enforce_rate_limit(
            factory, clock, key=f"sandbox:{client_ip(request)}", limit=10, window=HOUR
        )
        try:
            with unit_of_work(factory) as db:
                sandbox.clean_up(db, now=now)
        except SQLAlchemyError:
            log.exception("demo cleanup failed; the next new visitor tries again")
    with unit_of_work(factory) as db:
        if mine is None:
            mine, token = sandbox.create(db, now=now)
        user = sandbox.person(db, sandbox_id=mine.id, key=body.persona)
        session, csrf = auth.create_session(
            db, user_id=user.id, now=now, days=settings.session_days
        )
        result = me_response(user, csrf)
        lifetime = int((mine.expires_at - now).total_seconds())
    set_session_cookie(response, session, settings)
    response.set_cookie(
        SANDBOX_COOKIE,
        token or "",
        max_age=lifetime,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return result


@router.post("/race")
def run_race(body: RaceRequest, user: CsrfUser, factory: Factory, clock: ClockDep) -> RaceResponse:
    if user.sandbox_id is not None:
        enforce_rate_limit(factory, clock, key=f"race:{user.sandbox_id}", limit=5, window=HOUR)
    result = race.run(factory, viewer=user, doctor_id=body.doctor_id, now=clock.now())
    confirmed = sum(a.outcome == "confirmed" for a in result.attempts)
    return RaceResponse(
        doctor_name=result.doctor_name,
        start_at=result.start_at,
        attempts=[RaceAttempt(name=a.name, outcome=a.outcome, ms=a.ms) for a in result.attempts],
        confirmed=confirmed,
        refused=len(result.attempts) - confirmed,
    )
