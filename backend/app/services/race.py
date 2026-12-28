"""The race demo: many simultaneous bookings for one slot, through the real booking service."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.db.engine import is_busy, unit_of_work
from app.services import booking, sandbox
from app.services.auth import AuthUser
from app.services.doctors import next_available, visible_doctor

RACERS = 20


@dataclass(frozen=True)
class Attempt:
    name: str
    outcome: str
    ms: float


@dataclass(frozen=True)
class RaceResult:
    doctor_name: str
    start_at: datetime
    attempts: list[Attempt]


def run(
    factory: sessionmaker[Session], *, viewer: AuthUser, doctor_id: int, now: datetime
) -> RaceResult:
    if viewer.sandbox_id is None:
        raise AppError(403, "DEMO_ONLY", "The race test runs only in the demo.")
    with unit_of_work(factory) as db:
        doctor = visible_doctor(db, viewer=viewer, doctor_id=doctor_id)
        start_at = next_available(db, viewer, doctor, now)
        if start_at is None:
            raise AppError(
                409,
                "NO_OPEN_SLOT",
                "This doctor has no open times in the next 2 weeks to race for.",
            )
        bots = [
            AuthUser(b.id, b.full_name, b.email, b.role, b.timezone, b.sandbox_id, csrf_token="")
            for b in sandbox.race_bots(db, sandbox_id=viewer.sandbox_id, count=RACERS, now=now)
        ]
    barrier = threading.Barrier(RACERS)

    def attempt(bot: AuthUser) -> Attempt:
        barrier.wait(timeout=10)
        started = time.perf_counter()
        try:
            # Its own connection and transaction, like a separate person's request.
            with unit_of_work(factory) as db:
                booking.book(
                    db,
                    patient=bot,
                    doctor_id=doctor_id,
                    start_at=start_at,
                    idempotency_key="race",
                    now=now,
                )
            outcome = "confirmed"
        except AppError as exc:
            outcome = exc.code
        except OperationalError as exc:
            if not is_busy(exc):
                raise
            outcome = "BUSY"
        return Attempt(bot.full_name, outcome, round((time.perf_counter() - started) * 1000, 1))

    with ThreadPoolExecutor(max_workers=RACERS) as pool:
        attempts = list(pool.map(attempt, bots))
    return RaceResult(doctor.full_name, start_at, attempts)
