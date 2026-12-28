"""Engine, sessions, transactions and the per-doctor advisory lock."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import Settings


def make_engine(settings: Settings) -> Engine:
    kwargs: dict[str, Any] = {"pool_pre_ping": True, "pool_size": 10, "max_overflow": 20}
    if settings.serverless:
        # Serverless functions shouldn't hold pools; Neon's pooler (PgBouncer, transaction
        # mode) also can't keep server-side prepared statements.
        kwargs = {"poolclass": NullPool, "connect_args": {"prepare_threshold": None}}
    return create_engine(settings.database_url, **kwargs)


def make_sessionmaker(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


@contextmanager
def unit_of_work(factory: sessionmaker[Session]) -> Iterator[Session]:
    """One transaction: commit on success, roll back on any error."""
    session = factory()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


LOCK_TIMEOUT_MS = 10_000
BUSY_MESSAGE = "This calendar is busy. Please try again."


def is_busy(exc: OperationalError) -> bool:
    """55P03: a lock took too long. 40P01: Postgres broke a deadlock. Both are safe to retry."""
    return getattr(exc.orig, "sqlstate", None) in ("55P03", "40P01")


def _wait_limit(session: Session) -> None:
    """Give up on a stuck lock rather than hang; the API answers 503 BUSY."""
    session.execute(
        text("SELECT set_config('lock_timeout', :ms, true)"), {"ms": f"{LOCK_TIMEOUT_MS}ms"}
    )


def lock_patient(session: Session, patient_id: int) -> None:
    """Serialize one patient's bookings across doctors. Always taken after lock_doctor, never
    before it, so the two kinds of lock can't deadlock. (The two-argument form is a separate
    key space, so patient ids never collide with doctor ids.)"""
    session.execute(text("SELECT pg_advisory_xact_lock(1, :id)"), {"id": patient_id})


def lock_doctor(session: Session, doctor_id: int) -> None:
    """Serialize every write to one doctor's calendar until the transaction ends."""
    _wait_limit(session)
    session.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": doctor_id})
