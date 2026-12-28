"""Read models for appointments. A patient sees their own; a doctor sees their calendar."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import ColumnElement, Select, or_, select
from sqlalchemy.orm import Session, aliased

from app.db.models import Appointment, AppointmentEvent, Doctor, User
from app.services.auth import AuthUser
from app.services.booking import not_found

PAST_LIMIT = 50


@dataclass(frozen=True)
class AppointmentRow:
    appointment: Appointment
    doctor: User
    specialization: str
    patient: User


@dataclass(frozen=True)
class EventRow:
    event: AppointmentEvent
    actor_name: str
    actor_role: str


def _mine(viewer: AuthUser) -> ColumnElement[bool]:
    if viewer.role == "doctor":
        return Appointment.doctor_id == viewer.id
    return Appointment.patient_id == viewer.id


def _rows(db: Session, query: Select[Appointment, User, str, User]) -> list[AppointmentRow]:
    return [AppointmentRow(a, d, spec, p) for a, d, spec, p in db.execute(query).all()]


def _base(viewer: AuthUser) -> Select[Appointment, User, str, User]:
    doctor, patient = aliased(User), aliased(User)
    return (
        select(Appointment, doctor, Doctor.specialization, patient)
        .join(doctor, doctor.id == Appointment.doctor_id)
        .join(Doctor, Doctor.user_id == Appointment.doctor_id)
        .join(patient, patient.id == Appointment.patient_id)
        .where(_mine(viewer))
    )


def list_for(
    db: Session, *, viewer: AuthUser, when: Literal["upcoming", "past"], now: datetime
) -> list[AppointmentRow]:
    upcoming = (Appointment.status == "confirmed") & (Appointment.end_at > now)
    if when == "upcoming":
        return _rows(db, _base(viewer).where(upcoming).order_by(Appointment.start_at))
    past = or_(Appointment.status != "confirmed", Appointment.end_at <= now)
    query = _base(viewer).where(past).order_by(Appointment.start_at.desc()).limit(PAST_LIMIT)
    return _rows(db, query)


def confirmed_between(
    db: Session, *, viewer: AuthUser, start: datetime, end: datetime
) -> list[AppointmentRow]:
    query = _base(viewer).where(
        Appointment.status == "confirmed", Appointment.start_at < end, Appointment.end_at > start
    )
    return _rows(db, query.order_by(Appointment.start_at))


def get_for(db: Session, *, viewer: AuthUser, appointment_id: int) -> AppointmentRow:
    rows = _rows(db, _base(viewer).where(Appointment.id == appointment_id))
    if not rows:
        raise not_found()
    return rows[0]


def history_for(db: Session, *, viewer: AuthUser, appointment_id: int) -> list[EventRow]:
    get_for(db, viewer=viewer, appointment_id=appointment_id)  # 404 unless it is theirs
    query = (
        select(AppointmentEvent, User.full_name, User.role)
        .join(User, User.id == AppointmentEvent.actor_id)
        .where(AppointmentEvent.appointment_id == appointment_id)
        .order_by(AppointmentEvent.created_at, AppointmentEvent.id)
    )
    return [EventRow(e, name, role) for e, name, role in db.execute(query).all()]
