"""Open slots, computed on demand from weekly hours, blocked periods and confirmed bookings."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Appointment, BlockedPeriod, Doctor, User, WeeklyHour
from app.db.queries import hours_for
from app.domain.scheduling import Interval, Slot, WeeklyHours, generate_slots
from app.domain.zones import local_to_utc, to_zone

__all__ = [
    "DoctorRow",
    "Slot",
    "busy_intervals",
    "day_bounds",
    "doctor_hours",
    "load_doctor",
    "slots_for_doctor_day",
    "slots_for_patient_day",
]


@dataclass(frozen=True)
class DoctorRow:
    id: int
    full_name: str
    specialization: str
    bio: str
    timezone: str
    consultation_minutes: int
    sandbox_id: uuid.UUID | None


def load_doctor(db: Session, doctor_id: int) -> DoctorRow | None:
    row = db.execute(
        select(User, Doctor)
        .join(Doctor, Doctor.user_id == User.id)
        .where(User.id == doctor_id)
        # Never a copy cached earlier in this session: callers re-read under the doctor's lock.
        .execution_options(populate_existing=True)
    ).first()
    if row is None:
        return None
    user, doctor = row
    return DoctorRow(
        id=user.id,
        full_name=user.full_name,
        specialization=doctor.specialization,
        bio=doctor.bio,
        timezone=user.timezone,
        consultation_minutes=doctor.consultation_minutes,
        sandbox_id=user.sandbox_id,
    )


def doctor_hours(db: Session, doctor_id: int) -> WeeklyHours:
    return hours_for(db.scalars(select(WeeklyHour).where(WeeklyHour.doctor_id == doctor_id)))


def busy_intervals(
    db: Session,
    *,
    doctor_id: int,
    start: datetime,
    end: datetime,
    exclude_appointment_id: int | None = None,
) -> list[Interval]:
    """Confirmed appointments and blocked periods overlapping ``[start, end)``."""
    appts = select(Appointment.start_at, Appointment.end_at).where(
        Appointment.doctor_id == doctor_id,
        Appointment.status == "confirmed",
        Appointment.start_at < end,
        Appointment.end_at > start,
    )
    if exclude_appointment_id is not None:
        appts = appts.where(Appointment.id != exclude_appointment_id)
    blocks = select(BlockedPeriod.start_at, BlockedPeriod.end_at).where(
        BlockedPeriod.doctor_id == doctor_id,
        BlockedPeriod.start_at < end,
        BlockedPeriod.end_at > start,
    )
    rows = [*db.execute(appts).all(), *db.execute(blocks).all()]
    return [Interval(s, e) for s, e in rows]


def day_bounds(day: date, zone: str) -> tuple[datetime, datetime]:
    """UTC instants of local midnight at the start and end of ``day`` (23-25 hours apart)."""

    def midnight(d: date) -> datetime:
        # Midnight exists and is unambiguous in all three zones (DST changes happen at 01:00-02:00).
        return local_to_utc(datetime.combine(d, time.min), zone)

    return midnight(day), midnight(day + timedelta(days=1))


def slots_for_doctor_day(
    db: Session,
    *,
    doctor: DoctorRow,
    local_day: date,
    now: datetime,
    exclude_appointment_id: int | None = None,
    hours: WeeklyHours | None = None,
) -> list[Slot]:
    start, end = day_bounds(local_day, doctor.timezone)
    busy = busy_intervals(
        db,
        doctor_id=doctor.id,
        start=start,
        end=end,
        exclude_appointment_id=exclude_appointment_id,
    )
    return generate_slots(
        local_day=local_day,
        zone=doctor.timezone,
        hours=doctor_hours(db, doctor.id) if hours is None else hours,
        duration_min=doctor.consultation_minutes,
        busy=busy,
        now=now,
    )


def slots_for_patient_day(
    db: Session,
    *,
    doctor: DoctorRow,
    patient_zone: str,
    patient_day: date,
    now: datetime,
    exclude_appointment_id: int | None = None,
) -> list[Slot]:
    """Open slots whose start falls on ``patient_day`` in the patient's zone."""
    start, end = day_bounds(patient_day, patient_zone)
    if end <= now:
        return []
    first = to_zone(start, doctor.timezone).date()
    last = to_zone(end - timedelta(microseconds=1), doctor.timezone).date()
    hours = doctor_hours(db, doctor.id)
    found: dict[datetime, Slot] = {}
    day = first
    while day <= last:
        for slot in slots_for_doctor_day(
            db,
            doctor=doctor,
            local_day=day,
            now=now,
            exclude_appointment_id=exclude_appointment_id,
            hours=hours,
        ):
            if start <= slot.start < end:
                found[slot.start] = slot
        day += timedelta(days=1)
    return [found[k] for k in sorted(found)]
