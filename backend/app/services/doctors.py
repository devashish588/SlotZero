"""Doctor discovery for patients, always scoped to the viewer's sandbox."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models import Doctor, User
from app.domain.policies import MAX_DAYS_AHEAD
from app.domain.zones import to_zone
from app.services.auth import AuthUser
from app.services.availability import DoctorRow, Slot, load_doctor, slots_for_patient_day

NEXT_AVAILABLE_DAYS = 14


@dataclass(frozen=True)
class DoctorSummaryRow:
    doctor: DoctorRow
    next_available: datetime | None
    available_count: int | None


def _same_sandbox(viewer: AuthUser) -> ColumnElement[bool]:
    if viewer.sandbox_id is None:
        return User.sandbox_id.is_(None)
    return User.sandbox_id == viewer.sandbox_id


def _not_found() -> AppError:
    return AppError(404, "NOT_FOUND", "Doctor not found.")


def visible_doctor(db: Session, *, viewer: AuthUser, doctor_id: int) -> DoctorRow:
    doctor = load_doctor(db, doctor_id)
    if doctor is None or doctor.sandbox_id != viewer.sandbox_id:
        raise _not_found()
    return doctor


def patient_today(viewer: AuthUser, now: datetime) -> date:
    return to_zone(now, viewer.timezone).date()


def check_horizon(viewer: AuthUser, day: date, now: datetime) -> None:
    if day > patient_today(viewer, now) + timedelta(days=MAX_DAYS_AHEAD):
        raise AppError(422, "DATE_TOO_FAR", f"You can book up to {MAX_DAYS_AHEAD} days ahead.")


def open_slots(
    db: Session,
    *,
    viewer: AuthUser,
    doctor: DoctorRow,
    day: date,
    now: datetime,
    exclude_appointment_id: int | None = None,
) -> list[Slot]:
    check_horizon(viewer, day, now)
    return slots_for_patient_day(
        db,
        doctor=doctor,
        patient_zone=viewer.timezone,
        patient_day=day,
        now=now,
        exclude_appointment_id=exclude_appointment_id,
    )


def _next_available(
    db: Session, viewer: AuthUser, doctor: DoctorRow, now: datetime
) -> datetime | None:
    today = patient_today(viewer, now)
    for offset in range(NEXT_AVAILABLE_DAYS):
        slots = slots_for_patient_day(
            db,
            doctor=doctor,
            patient_zone=viewer.timezone,
            patient_day=today + timedelta(days=offset),
            now=now,
        )
        if slots:
            return slots[0].start
    return None


def search(
    db: Session,
    *,
    viewer: AuthUser,
    name: str,
    specialization: str,
    available_on: date | None,
    now: datetime,
) -> list[DoctorSummaryRow]:
    query = (
        select(User.id)
        .join(Doctor, Doctor.user_id == User.id)
        .where(User.role == "doctor", _same_sandbox(viewer))
        .order_by(User.full_name)
    )
    if name.strip():
        query = query.where(User.full_name.icontains(name.strip(), autoescape=True))
    if specialization.strip():
        query = query.where(
            Doctor.specialization.icontains(specialization.strip(), autoescape=True)
        )
    if available_on is not None:
        check_horizon(viewer, available_on, now)
    results: list[DoctorSummaryRow] = []
    for doctor_id in db.scalars(query):
        doctor = load_doctor(db, doctor_id)
        if doctor is None:
            continue
        count: int | None = None
        if available_on is not None:
            count = len(
                slots_for_patient_day(
                    db,
                    doctor=doctor,
                    patient_zone=viewer.timezone,
                    patient_day=available_on,
                    now=now,
                )
            )
            if count == 0:
                continue
        results.append(DoctorSummaryRow(doctor, _next_available(db, viewer, doctor, now), count))
    return results
