"""The database itself enforces the brief's hardest rules."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Appointment, Sandbox, User
from tests.factories import CREATED, make_doctor, make_patient

T10 = datetime(2027, 1, 11, 10, 0, tzinfo=UTC)


def appointment(
    doctor: User, patient: User, start: datetime, minutes: int = 30, **kw: object
) -> Appointment:
    fields: dict[str, object] = {
        "doctor_id": doctor.id,
        "patient_id": patient.id,
        "start_at": start,
        "end_at": start + timedelta(minutes=minutes),
        "status": "confirmed",
        "idempotency_key": f"k-{start.isoformat()}-{patient.id}",
        "created_at": CREATED,
        "updated_at": CREATED,
    }
    fields.update(kw)
    return Appointment(**fields)


def pgcode(exc: IntegrityError) -> str | None:
    return getattr(exc.orig, "sqlstate", None)


def expect_violation(db: Session, code: str, action: Callable[[], None]) -> None:
    with pytest.raises(IntegrityError) as caught:
        action()
        db.flush()
    assert pgcode(caught.value) == code
    db.rollback()


def test_migration_creates_all_tables(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names())
    assert {
        "sandboxes",
        "users",
        "doctors",
        "weekly_hours",
        "blocked_periods",
        "appointments",
        "appointment_events",
        "sessions",
        "rate_limits",
        "notifications",
    } <= tables


def test_overlapping_confirmed_rejected_by_database(db: Session) -> None:
    doctor, patient = make_doctor(db), make_patient(db)
    other = make_patient(db, email="sam@test.dev", zone="America/New_York", full_name="Sam")
    db.add(appointment(doctor, patient, T10))
    db.flush()
    expect_violation(
        db,
        "23P01",
        lambda: db.add(appointment(doctor, other, T10 + timedelta(minutes=15))),
    )


def test_adjacent_confirmed_allowed(db: Session) -> None:
    doctor, patient = make_doctor(db), make_patient(db)
    db.add(appointment(doctor, patient, T10))
    db.add(appointment(doctor, patient, T10 + timedelta(minutes=30)))
    db.flush()


def test_cancelled_does_not_block(db: Session) -> None:
    doctor, patient = make_doctor(db), make_patient(db)
    db.add(appointment(doctor, patient, T10, status="cancelled", idempotency_key="a"))
    db.add(appointment(doctor, patient, T10, idempotency_key="b"))
    db.flush()


def test_other_doctor_same_time_allowed(db: Session) -> None:
    meera, patient = make_doctor(db), make_patient(db)
    alex = make_doctor(db, email="alex@test.dev", zone="America/New_York", full_name="Dr. Alex")
    db.add(appointment(meera, patient, T10, idempotency_key="a"))
    db.add(appointment(alex, patient, T10, idempotency_key="b"))
    db.flush()


def test_idempotency_key_unique_per_patient(db: Session) -> None:
    doctor, patient = make_doctor(db), make_patient(db)
    db.add(appointment(doctor, patient, T10, idempotency_key="same"))
    db.flush()
    expect_violation(
        db,
        "23505",
        lambda: db.add(
            appointment(doctor, patient, T10 + timedelta(hours=2), idempotency_key="same")
        ),
    )


def test_email_unique_case_insensitive(db: Session) -> None:
    make_patient(db, email="A@x.dev")
    expect_violation(db, "23505", lambda: make_patient(db, email="a@x.dev"))


def test_timezone_check_rejects_utc(db: Session) -> None:
    expect_violation(db, "23514", lambda: make_patient(db, zone="UTC"))


def test_consultation_minutes_check(db: Session) -> None:
    expect_violation(db, "23514", lambda: make_doctor(db, minutes=45))


def test_delete_sandbox_cascades(db: Session) -> None:
    sandbox = Sandbox(token_hash="h", created_at=CREATED, expires_at=CREATED + timedelta(days=1))
    db.add(sandbox)
    db.flush()
    doctor = make_doctor(db, sandbox_id=sandbox.id)
    patient = make_patient(db, sandbox_id=sandbox.id)
    db.add(appointment(doctor, patient, T10))
    db.flush()
    db.delete(sandbox)
    db.flush()
    db.expire_all()
    remaining = db.execute(text("SELECT count(*) FROM users")).scalar_one()
    appts = db.execute(text("SELECT count(*) FROM appointments")).scalar_one()
    assert (remaining, appts) == (0, 0)


def test_models_match_migration(engine: Engine) -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.db.models import Base

    with engine.connect() as conn:
        diffs = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diffs == []
