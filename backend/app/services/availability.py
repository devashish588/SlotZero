"""Open slots, computed on demand from weekly hours, blocked periods and confirmed bookings."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Appointment, BlockedPeriod, Doctor, User, WeeklyHour
from app.db.queries import hours_for
from app.domain.scheduling import DURATIONS, Interval, Slot, WeeklyHours, generate_slots
from app.domain.zones import local_to_utc, to_zone

__all__ = [
    "DoctorCalendar",
    "DoctorRow",
    "Slot",
    "busy_intervals",
    "day_bounds",
    "doctor_hours",
    "doctor_row",
    "load_calendars",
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
    return doctor_row(*row)


def doctor_row(user: User, doctor: Doctor) -> DoctorRow:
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
        hours=doctor_hours(db, doctor.id),
        duration_min=doctor.consultation_minutes,
        busy=busy,
        now=now,
    )


@dataclass(frozen=True)
class DoctorCalendar:
    """One doctor's hours and busy times over a period, held in memory."""

    doctor: DoctorRow
    hours: WeeklyHours
    busy: list[Interval]

    def patient_day(self, patient_zone: str, day: date, now: datetime) -> list[Slot]:
        """Open slots whose start falls on ``day`` in the patient's zone."""
        start, end = day_bounds(day, patient_zone)
        if end <= now:
            return []
        zone = self.doctor.timezone
        local_day = to_zone(start, zone).date()
        last = to_zone(end - timedelta(microseconds=1), zone).date()
        found: list[Slot] = []
        while local_day <= last:
            slots = generate_slots(
                local_day=local_day,
                zone=zone,
                hours=self.hours,
                duration_min=self.doctor.consultation_minutes,
                busy=self.busy,
                now=now,
            )
            found += [s for s in slots if start <= s.start < end]
            local_day += timedelta(days=1)
        return found


def load_calendars(
    db: Session,
    doctors: Sequence[DoctorRow],
    *,
    start: datetime,
    end: datetime,
    exclude_appointment_id: int | None = None,
) -> list[DoctorCalendar]:
    """Calendars for many doctors in three queries, however many doctors or days there are."""
    ids = [d.id for d in doctors]
    # A slot starting just before ``end`` runs past it, so look one appointment further.
    end += timedelta(minutes=max(DURATIONS))
    hours: dict[int, list[WeeklyHour]] = defaultdict(list)
    for row in db.scalars(select(WeeklyHour).where(WeeklyHour.doctor_id.in_(ids))):
        hours[row.doctor_id].append(row)
    booked = select(Appointment.doctor_id, Appointment.start_at, Appointment.end_at).where(
        Appointment.doctor_id.in_(ids),
        Appointment.status == "confirmed",
        Appointment.start_at < end,
        Appointment.end_at > start,
    )
    if exclude_appointment_id is not None:
        booked = booked.where(Appointment.id != exclude_appointment_id)
    blocked = select(BlockedPeriod.doctor_id, BlockedPeriod.start_at, BlockedPeriod.end_at).where(
        BlockedPeriod.doctor_id.in_(ids), BlockedPeriod.start_at < end, BlockedPeriod.end_at > start
    )
    busy: dict[int, list[Interval]] = defaultdict(list)
    for doctor_id, first, last in [*db.execute(booked).all(), *db.execute(blocked).all()]:
        busy[doctor_id].append(Interval(first, last))
    return [DoctorCalendar(d, hours_for(hours[d.id]), busy[d.id]) for d in doctors]


def slots_for_patient_day(
    db: Session,
    *,
    doctor: DoctorRow,
    patient_zone: str,
    patient_day: date,
    now: datetime,
    exclude_appointment_id: int | None = None,
) -> list[Slot]:
    start, end = day_bounds(patient_day, patient_zone)
    [calendar] = load_calendars(
        db, [doctor], start=start, end=end, exclude_appointment_id=exclude_appointment_id
    )
    return calendar.patient_day(patient_zone, patient_day, now)
