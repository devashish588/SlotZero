"""Test data builders. All data is fictional."""

from __future__ import annotations

from datetime import UTC, datetime, time
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Appointment, Doctor, User, WeeklyHour
from app.domain.scheduling import TimeRange, WeeklyHours
from app.services.auth import AuthUser

CREATED = datetime(2027, 1, 1, tzinfo=UTC)
WEEKDAY_HOURS: WeeklyHours = {
    d: [TimeRange(time(9, 0), time(12, 0)), TimeRange(time(13, 0), time(17, 0))] for d in range(5)
}


def make_patient(
    db: Session,
    *,
    email: str = "asha@test.dev",
    zone: str = "Asia/Kolkata",
    full_name: str = "Asha Verma",
    password: str | None = None,
    sandbox_id: UUID | None = None,
) -> User:
    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password) if password else "!",
        role="patient",
        timezone=zone,
        sandbox_id=sandbox_id,
        created_at=CREATED,
    )
    db.add(user)
    db.flush()
    return user


def make_doctor(
    db: Session,
    *,
    email: str = "meera@test.dev",
    zone: str = "Europe/London",
    full_name: str = "Dr. Meera Sharma",
    specialization: str = "General Practitioner",
    minutes: int = 30,
    hours: WeeklyHours | None = None,
    password: str | None = None,
    sandbox_id: UUID | None = None,
) -> User:
    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password) if password else "!",
        role="doctor",
        timezone=zone,
        sandbox_id=sandbox_id,
        created_at=CREATED,
    )
    db.add(user)
    db.flush()
    db.add(Doctor(user_id=user.id, specialization=specialization, consultation_minutes=minutes))
    for weekday, ranges in (WEEKDAY_HOURS if hours is None else hours).items():
        for item in ranges:
            db.add(
                WeeklyHour(
                    doctor_id=user.id, weekday=weekday, start_local=item.start, end_local=item.end
                )
            )
    db.flush()
    return user


def make_appointment(
    db: Session,
    *,
    doctor: User,
    patient: User,
    start: datetime,
    minutes: int = 30,
    status: str = "confirmed",
    key: str | None = None,
) -> Appointment:
    from datetime import timedelta

    appt = Appointment(
        doctor_id=doctor.id,
        patient_id=patient.id,
        start_at=start,
        end_at=start + timedelta(minutes=minutes),
        status=status,
        idempotency_key=key or f"f-{start.isoformat()}-{patient.id}-{status}",
        created_at=CREATED,
        updated_at=CREATED,
    )
    db.add(appt)
    db.flush()
    return appt


def make_block(db: Session, *, doctor: User, start: datetime, end: datetime) -> None:
    from app.db.models import BlockedPeriod

    db.add(BlockedPeriod(doctor_id=doctor.id, start_at=start, end_at=end, created_at=CREATED))
    db.flush()


def as_auth(user: User) -> AuthUser:

    return AuthUser(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        timezone=user.timezone,
        sandbox_id=user.sandbox_id,
        csrf_token="test",
    )
