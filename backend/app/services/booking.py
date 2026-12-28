"""Booking, cancelling and rescheduling: the core of SlotZero (PRD §6.3).

Every write that touches one doctor's calendar first takes that doctor's advisory lock, so
the availability re-check and the write can't interleave with another booking or a schedule
change. The appointments_no_overlap exclusion constraint is the last line of defence.
Functions flush but never commit; the caller owns the transaction.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.engine import lock_doctor, lock_patient
from app.db.models import Appointment, AppointmentEvent, Notification, User
from app.domain.policies import MAX_DAYS_AHEAD, patient_can_change
from app.domain.scheduling import Slot
from app.domain.zones import to_zone
from app.services.auth import AuthUser
from app.services.availability import DoctorRow, slots_for_doctor_day
from app.services.doctors import visible_doctor

EXCLUSION_VIOLATION = "23P01"
UNIQUE_VIOLATION = "23505"


@dataclass(frozen=True)
class BookingResult:
    appointment: Appointment
    created: bool


def slot_taken() -> AppError:
    return AppError(409, "SLOT_TAKEN", "Someone just booked that time. Please choose another slot.")


def slot_unavailable(
    message: str = "That time isn't available. Please choose another slot.",
) -> AppError:
    return AppError(409, "SLOT_UNAVAILABLE", message)


def not_found() -> AppError:
    return AppError(404, "NOT_FOUND", "Appointment not found.")


def _sqlstate(exc: IntegrityError) -> str | None:
    return getattr(exc.orig, "sqlstate", None)


def _overlaps_confirmed(
    db: Session, *, doctor_id: int, start: datetime, end: datetime, exclude_id: int | None
) -> bool:
    query = select(Appointment.id).where(
        Appointment.doctor_id == doctor_id,
        Appointment.status == "confirmed",
        Appointment.start_at < end,
        Appointment.end_at > start,
    )
    if exclude_id is not None:
        query = query.where(Appointment.id != exclude_id)
    return db.scalar(query.limit(1)) is not None


def _require_patient_free(
    db: Session,
    *,
    viewer: AuthUser,
    patient_id: int,
    start: datetime,
    end: datetime,
    exclude_id: int | None,
) -> None:
    """Nobody can attend two appointments at once, even with different doctors."""
    lock_patient(db, patient_id)
    query = (
        select(User.full_name)
        .join(Appointment, Appointment.doctor_id == User.id)
        .where(
            Appointment.patient_id == patient_id,
            Appointment.status == "confirmed",
            Appointment.start_at < end,
            Appointment.end_at > start,
        )
    )
    if exclude_id is not None:
        query = query.where(Appointment.id != exclude_id)
    doctor_name = db.scalar(query.limit(1))
    if doctor_name is None:
        return
    if viewer.id == patient_id:
        message = f"You already have an appointment with {doctor_name} at that time."
    else:
        message = "The patient has another appointment at that time."
    raise AppError(409, "PATIENT_BUSY", message)


def require_open_slot(
    db: Session,
    *,
    viewer: AuthUser,
    patient_id: int,
    doctor: DoctorRow,
    start_at: datetime,
    now: datetime,
    exclude_appointment_id: int | None = None,
) -> Slot:
    """Re-check a requested start against live availability. Call with the doctor locked."""
    if start_at <= now:
        raise slot_unavailable("That time has already passed.")
    last_day = to_zone(now, viewer.timezone).date() + timedelta(days=MAX_DAYS_AHEAD)
    if to_zone(start_at, viewer.timezone).date() > last_day:
        raise slot_unavailable(f"You can book up to {MAX_DAYS_AHEAD} days ahead.")
    end_at = start_at + timedelta(minutes=doctor.consultation_minutes)
    _require_patient_free(
        db,
        viewer=viewer,
        patient_id=patient_id,
        start=start_at,
        end=end_at,
        exclude_id=exclude_appointment_id,
    )
    if _overlaps_confirmed(
        db, doctor_id=doctor.id, start=start_at, end=end_at, exclude_id=exclude_appointment_id
    ):
        raise slot_taken()
    local_day = to_zone(start_at, doctor.timezone).date()
    for slot in slots_for_doctor_day(
        db,
        doctor=doctor,
        local_day=local_day,
        now=now,
        exclude_appointment_id=exclude_appointment_id,
    ):
        if slot.start == start_at:
            return slot
    raise slot_unavailable()


def _event(
    db: Session,
    *,
    appt: Appointment,
    actor_id: int,
    action: str,
    now: datetime,
    old_start: datetime | None = None,
    new_start: datetime | None = None,
    reason: str | None = None,
) -> None:
    """Record who did what, and notify the other party in the same transaction."""
    event = AppointmentEvent(
        appointment_id=appt.id,
        actor_id=actor_id,
        action=action,
        old_start_at=old_start,
        new_start_at=new_start,
        reason=reason,
        created_at=now,
    )
    db.add(event)
    db.flush()
    other = appt.doctor_id if actor_id == appt.patient_id else appt.patient_id
    db.add(Notification(user_id=other, event_id=event.id, created_at=now))


def _by_key(db: Session, patient_id: int, key: str) -> Appointment | None:
    return db.scalar(
        select(Appointment).where(
            Appointment.patient_id == patient_id, Appointment.idempotency_key == key
        )
    )


def _replay(existing: Appointment, doctor_id: int, start_at: datetime) -> BookingResult:
    if existing.doctor_id == doctor_id and existing.start_at == start_at:
        if existing.status != "confirmed":
            raise AppError(
                409, "BOOKING_CANCELLED", "You cancelled this booking. Choose a time to book again."
            )
        return BookingResult(existing, created=False)
    raise AppError(
        409,
        "IDEMPOTENCY_KEY_REUSED",
        "This booking request was already used for a different time. Refresh and try again.",
    )


def book(
    db: Session,
    *,
    patient: AuthUser,
    doctor_id: int,
    start_at: datetime,
    idempotency_key: str,
    now: datetime,
) -> BookingResult:
    visible_doctor(db, viewer=patient, doctor_id=doctor_id)  # 404 before taking any lock
    lock_doctor(db, doctor_id)
    # Read again: the doctor may have changed zone or length while we waited for the lock.
    doctor = visible_doctor(db, viewer=patient, doctor_id=doctor_id)
    existing = _by_key(db, patient.id, idempotency_key)
    if existing is not None:
        return _replay(existing, doctor.id, start_at)
    slot = require_open_slot(
        db, viewer=patient, patient_id=patient.id, doctor=doctor, start_at=start_at, now=now
    )
    appointment = Appointment(
        doctor_id=doctor.id,
        patient_id=patient.id,
        start_at=slot.start,
        end_at=slot.end,
        status="confirmed",
        idempotency_key=idempotency_key,
        created_at=now,
        updated_at=now,
    )
    try:
        with db.begin_nested():
            db.add(appointment)
    except IntegrityError as exc:
        if _sqlstate(exc) == EXCLUSION_VIOLATION:
            raise slot_taken() from exc
        if _sqlstate(exc) == UNIQUE_VIOLATION:
            raced = _by_key(db, patient.id, idempotency_key)
            if raced is not None:
                return _replay(raced, doctor.id, start_at)
        raise
    _event(
        db,
        appt=appointment,
        actor_id=patient.id,
        action="booked",
        now=now,
        new_start=slot.start,
    )
    db.flush()
    return BookingResult(appointment, created=True)


def own_appointment(db: Session, *, viewer: AuthUser, appointment_id: int) -> Appointment:
    """The appointment, if the viewer is its patient or its doctor; otherwise 404."""
    appt = db.get(Appointment, appointment_id)
    owner = (
        None if appt is None else (appt.doctor_id if viewer.role == "doctor" else appt.patient_id)
    )
    if appt is None or owner != viewer.id:
        raise not_found()
    return appt


def _own_locked(db: Session, *, viewer: AuthUser, appointment_id: int) -> Appointment:
    appt = own_appointment(db, viewer=viewer, appointment_id=appointment_id)
    lock_doctor(db, appt.doctor_id)
    db.refresh(appt, with_for_update=True)
    return appt


def _cancel(
    db: Session, *, appt: Appointment, actor: AuthUser, now: datetime, reason: str | None = None
) -> Appointment:
    appt.status = "cancelled"
    appt.cancelled_by = actor.id
    appt.cancel_reason = reason
    appt.updated_at = now
    _event(
        db,
        appt=appt,
        actor_id=actor.id,
        action="cancelled",
        now=now,
        old_start=appt.start_at,
        reason=reason,
    )
    db.flush()
    return appt


def with_booked_length(doctor: DoctorRow, appt: Appointment) -> DoctorRow:
    """A moved appointment keeps the length it was booked with, not the doctor's current one."""
    minutes = int((appt.end_at - appt.start_at).total_seconds() // 60)
    return replace(doctor, consultation_minutes=minutes)


def _move(
    db: Session,
    *,
    appt: Appointment,
    actor: AuthUser,
    new_start_at: datetime,
    now: datetime,
    reason: str | None = None,
) -> Appointment:
    """Shared by patients and doctors; any failure leaves the original untouched."""
    if new_start_at == appt.start_at:
        raise AppError(409, "SAME_TIME", "The appointment is already at that time.")
    doctor = with_booked_length(visible_doctor(db, viewer=actor, doctor_id=appt.doctor_id), appt)
    slot = require_open_slot(
        db,
        viewer=actor,
        patient_id=appt.patient_id,
        doctor=doctor,
        start_at=new_start_at,
        now=now,
        exclude_appointment_id=appt.id,
    )
    old_start = appt.start_at
    try:
        with db.begin_nested():
            appt.start_at, appt.end_at, appt.updated_at = slot.start, slot.end, now
    except IntegrityError as exc:
        if _sqlstate(exc) == EXCLUSION_VIOLATION:
            raise slot_taken() from exc
        raise
    _event(
        db,
        appt=appt,
        actor_id=actor.id,
        action="rescheduled",
        now=now,
        old_start=old_start,
        new_start=slot.start,
        reason=reason,
    )
    db.flush()
    return appt


def cancel_by_patient(
    db: Session, *, patient: AuthUser, appointment_id: int, now: datetime
) -> Appointment:
    appt = _own_locked(db, viewer=patient, appointment_id=appointment_id)
    if appt.status != "confirmed":
        raise AppError(409, "ALREADY_CANCELLED", "This appointment is already cancelled.")
    if not patient_can_change(appt.start_at, now):
        raise AppError(
            409,
            "CANCEL_WINDOW_CLOSED",
            "Appointments can be cancelled up to 2 hours before they start.",
        )
    return _cancel(db, appt=appt, actor=patient, now=now)


def reschedule_by_patient(
    db: Session, *, patient: AuthUser, appointment_id: int, new_start_at: datetime, now: datetime
) -> Appointment:
    appt = _own_locked(db, viewer=patient, appointment_id=appointment_id)
    if appt.status != "confirmed":
        raise AppError(409, "NOT_CONFIRMED", "Only confirmed appointments can be rescheduled.")
    if not patient_can_change(appt.start_at, now):
        raise AppError(
            409,
            "CHANGE_WINDOW_CLOSED",
            "Appointments can be rescheduled up to 2 hours before they start.",
        )
    return _move(db, appt=appt, actor=patient, new_start_at=new_start_at, now=now)


def _doctors_changeable(
    db: Session, *, doctor: AuthUser, appointment_id: int, now: datetime
) -> Appointment:
    appt = _own_locked(db, viewer=doctor, appointment_id=appointment_id)
    if appt.status != "confirmed":
        raise AppError(409, "ALREADY_CANCELLED", "This appointment is already cancelled.")
    if appt.start_at <= now:
        raise AppError(409, "ALREADY_STARTED", "This appointment has already started.")
    return appt


def cancel_by_doctor(
    db: Session, *, doctor: AuthUser, appointment_id: int, reason: str, now: datetime
) -> Appointment:
    """No 2-hour cutoff for doctors, but the patient always gets a reason."""
    appt = _doctors_changeable(db, doctor=doctor, appointment_id=appointment_id, now=now)
    return _cancel(db, appt=appt, actor=doctor, now=now, reason=reason)


def reschedule_by_doctor(
    db: Session,
    *,
    doctor: AuthUser,
    appointment_id: int,
    new_start_at: datetime,
    reason: str,
    now: datetime,
) -> Appointment:
    appt = _doctors_changeable(db, doctor=doctor, appointment_id=appointment_id, now=now)
    return _move(db, appt=appt, actor=doctor, new_start_at=new_start_at, now=now, reason=reason)
