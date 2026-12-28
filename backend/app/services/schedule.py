"""A doctor's weekly hours, blocked time and calendar.

Writes take the doctor's lock and refuse any change that would strand a confirmed booking:
nothing is saved and the clashing appointments are listed, so bookings never silently vanish.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict
from app.db.engine import lock_doctor
from app.db.models import Appointment, BlockedPeriod, Doctor, User, WeeklyHour
from app.db.queries import weekly_hour_rows
from app.domain.scheduling import (
    Interval,
    ScheduleError,
    WeeklyHours,
    hours_contain,
    validate_weekly_hours,
)
from app.domain.zones import LocalTimeError, local_to_utc
from app.services.auth import AuthUser
from app.services.availability import DoctorRow, day_bounds, doctor_hours, load_doctor

MAX_CALENDAR_DAYS = 31


@dataclass(frozen=True)
class Settings:
    timezone: str
    consultation_minutes: int
    hours: WeeklyHours


def _doctor(db: Session, doctor_id: int) -> DoctorRow:
    doctor = load_doctor(db, doctor_id)
    if doctor is None:
        raise AppError(404, "NOT_FOUND", "Doctor not found.")
    return doctor


def _conflict(appointment: Appointment, patient_name: str) -> Conflict:
    return Conflict(appointment.id, patient_name, appointment.start_at, appointment.end_at)


def get_settings(db: Session, *, doctor: AuthUser) -> Settings:
    row = _doctor(db, doctor.id)
    return Settings(row.timezone, row.consultation_minutes, doctor_hours(db, doctor.id))


def update_settings(db: Session, *, doctor: AuthUser, new: Settings, now: datetime) -> None:
    try:
        hours = validate_weekly_hours(new.hours)
    except ScheduleError as exc:
        raise AppError(422, "INVALID_HOURS", str(exc)) from exc
    lock_doctor(db, doctor.id)
    booked = db.execute(
        select(Appointment, User.full_name)
        .join(User, User.id == Appointment.patient_id)
        .where(
            Appointment.doctor_id == doctor.id,
            Appointment.status == "confirmed",
            Appointment.end_at > now,
        )
        .order_by(Appointment.start_at)
    ).all()
    conflicts = [
        _conflict(a, name)
        for a, name in booked
        if not hours_contain(
            zone=new.timezone, hours=hours, interval=Interval(a.start_at, a.end_at)
        )
    ]
    if conflicts:
        raise AppError(
            409,
            "SCHEDULE_CONFLICT",
            "Not saved: these bookings would fall outside your new hours. "
            "Move or cancel them first.",
            conflicts,
        )
    db.execute(delete(WeeklyHour).where(WeeklyHour.doctor_id == doctor.id))
    db.add_all(weekly_hour_rows(doctor.id, hours))
    db.execute(
        update(Doctor)
        .where(Doctor.user_id == doctor.id)
        .values(consultation_minutes=new.consultation_minutes)
    )
    db.execute(update(User).where(User.id == doctor.id).values(timezone=new.timezone))
    db.flush()


def list_blocks(db: Session, *, doctor: AuthUser, now: datetime) -> list[BlockedPeriod]:
    query = (
        select(BlockedPeriod)
        .where(BlockedPeriod.doctor_id == doctor.id, BlockedPeriod.end_at > now)
        .order_by(BlockedPeriod.start_at)
    )
    return list(db.scalars(query))


def create_block(
    db: Session,
    *,
    doctor: AuthUser,
    start_local: datetime,
    end_local: datetime,
    label: str,
    now: datetime,
) -> BlockedPeriod:
    if end_local <= start_local:
        raise AppError(422, "INVALID_BLOCK", "Blocked time must end after it starts.")
    lock_doctor(db, doctor.id)
    zone = _doctor(db, doctor.id).timezone  # read under the lock: it may have just changed
    try:
        start, end = local_to_utc(start_local, zone), local_to_utc(end_local, zone)
    except LocalTimeError as exc:
        raise AppError(422, "INVALID_LOCAL_TIME", str(exc)) from exc
    if end <= now:
        raise AppError(422, "INVALID_BLOCK", "That time is in the past.")
    booked = db.execute(
        select(Appointment, User.full_name)
        .join(User, User.id == Appointment.patient_id)
        .where(
            Appointment.doctor_id == doctor.id,
            Appointment.status == "confirmed",
            Appointment.end_at > now,
            Appointment.start_at < end,
            Appointment.end_at > start,
        )
        .order_by(Appointment.start_at)
    ).all()
    if booked:
        raise AppError(
            409,
            "BLOCK_CONFLICT",
            "Not blocked: you have bookings in that time. Move or cancel them first.",
            [_conflict(a, name) for a, name in booked],
        )
    block = BlockedPeriod(
        doctor_id=doctor.id,
        start_at=start,
        end_at=end,
        label=label or "Unavailable",
        created_at=now,
    )
    db.add(block)
    db.flush()
    return block


def delete_block(db: Session, *, doctor: AuthUser, block_id: int) -> None:
    lock_doctor(db, doctor.id)
    removed = db.scalar(
        delete(BlockedPeriod)
        .where(BlockedPeriod.id == block_id, BlockedPeriod.doctor_id == doctor.id)
        .returning(BlockedPeriod.id)
    )
    if removed is None:
        raise AppError(404, "NOT_FOUND", "Blocked time not found.")


def calendar_bounds(first: date, last: date, zone: str) -> tuple[datetime, datetime]:
    if last < first or (last - first).days >= MAX_CALENDAR_DAYS:
        raise AppError(422, "INVALID_RANGE", f"Choose between 1 and {MAX_CALENDAR_DAYS} days.")
    return day_bounds(first, zone)[0], day_bounds(last, zone)[1]


def blocks_between(
    db: Session, *, doctor: AuthUser, start: datetime, end: datetime
) -> list[BlockedPeriod]:
    query = (
        select(BlockedPeriod)
        .where(
            BlockedPeriod.doctor_id == doctor.id,
            BlockedPeriod.start_at < end,
            BlockedPeriod.end_at > start,
        )
        .order_by(BlockedPeriod.start_at)
    )
    return list(db.scalars(query))
