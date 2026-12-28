from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, cast

from fastapi import APIRouter, Response, status

from app.api.deps import (
    ClockDep,
    CurrentUser,
    Factory,
    PatientWriter,
    enforce_rate_limit,
)
from app.db.engine import unit_of_work
from app.domain.policies import patient_can_change
from app.schemas.appointments import (
    AppointmentOut,
    BookRequest,
    DoctorBrief,
    EventOut,
    PersonOut,
    RescheduleRequest,
)
from app.schemas.common import Id
from app.services import appointments, booking
from app.services.ics import appointment_ics

router = APIRouter(tags=["appointments"])

WRITE_LIMIT = 30
WRITE_WINDOW = timedelta(hours=1)


def appointment_out(row: appointments.AppointmentRow, now: datetime) -> AppointmentOut:
    a = row.appointment
    return AppointmentOut(
        id=a.id,
        doctor=DoctorBrief(
            id=row.doctor.id,
            full_name=row.doctor.full_name,
            specialization=row.specialization,
            timezone=row.doctor.timezone,
        ),
        patient=PersonOut(
            id=row.patient.id, full_name=row.patient.full_name, timezone=row.patient.timezone
        ),
        start_at=a.start_at,
        end_at=a.end_at,
        status=cast(Literal["confirmed", "cancelled"], a.status),
        cancel_reason=a.cancel_reason,
        created_at=a.created_at,
        can_change=a.status == "confirmed" and patient_can_change(a.start_at, now),
    )


def _limit_writes(factory: Factory, clock: ClockDep, user_id: int) -> None:
    enforce_rate_limit(
        factory, clock, key=f"book:{user_id}", limit=WRITE_LIMIT, window=WRITE_WINDOW
    )


@router.post("/appointments", status_code=status.HTTP_201_CREATED)
def book(
    body: BookRequest,
    response: Response,
    user: PatientWriter,
    factory: Factory,
    clock: ClockDep,
) -> AppointmentOut:
    _limit_writes(factory, clock, user.id)
    now = clock.now()
    with unit_of_work(factory) as db:
        result = booking.book(
            db,
            patient=user,
            doctor_id=body.doctor_id,
            start_at=body.start_at,
            idempotency_key=body.idempotency_key,
            now=now,
        )
        out = appointment_out(
            appointments.get_for(db, viewer=user, appointment_id=result.appointment.id), now
        )
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return out


@router.get("/appointments")
def list_appointments(
    user: CurrentUser,
    factory: Factory,
    clock: ClockDep,
    when: Literal["upcoming", "past"] = "upcoming",
) -> list[AppointmentOut]:
    now = clock.now()
    with factory() as db:
        rows = appointments.list_for(db, viewer=user, when=when, now=now)
        return [appointment_out(r, now) for r in rows]


@router.get("/appointments/{appointment_id}")
def get_appointment(
    appointment_id: Id, user: CurrentUser, factory: Factory, clock: ClockDep
) -> AppointmentOut:
    with factory() as db:
        row = appointments.get_for(db, viewer=user, appointment_id=appointment_id)
        return appointment_out(row, clock.now())


@router.get("/appointments/{appointment_id}/history")
def history(appointment_id: Id, user: CurrentUser, factory: Factory) -> list[EventOut]:
    with factory() as db:
        rows = appointments.history_for(db, viewer=user, appointment_id=appointment_id)
        return [
            EventOut(
                action=cast(Literal["booked", "cancelled", "rescheduled"], r.event.action),
                actor_name=r.actor_name,
                actor_role=r.actor_role,
                created_at=r.event.created_at,
                old_start_at=r.event.old_start_at,
                new_start_at=r.event.new_start_at,
                reason=r.event.reason,
            )
            for r in rows
        ]


@router.get("/appointments/{appointment_id}/calendar.ics", response_class=Response)
def calendar_file(appointment_id: Id, user: CurrentUser, factory: Factory) -> Response:
    with factory() as db:
        row = appointments.get_for(db, viewer=user, appointment_id=appointment_id)
    a = row.appointment
    if a.status != "confirmed":
        raise booking.not_found()
    other = row.patient if user.role == "doctor" else row.doctor
    content = appointment_ics(
        appointment_id=a.id,
        start=a.start_at,
        end=a.end_at,
        updated=a.updated_at,
        summary=f"Appointment with {other.full_name}",
    )
    return Response(
        content,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="slotzero-{a.id}.ics"'},
    )


@router.post("/appointments/{appointment_id}/cancel")
def cancel(
    appointment_id: Id, user: PatientWriter, factory: Factory, clock: ClockDep
) -> AppointmentOut:
    _limit_writes(factory, clock, user.id)
    now = clock.now()
    with unit_of_work(factory) as db:
        booking.cancel_by_patient(db, patient=user, appointment_id=appointment_id, now=now)
        return appointment_out(
            appointments.get_for(db, viewer=user, appointment_id=appointment_id), now
        )


@router.post("/appointments/{appointment_id}/reschedule")
def reschedule(
    appointment_id: Id,
    body: RescheduleRequest,
    user: PatientWriter,
    factory: Factory,
    clock: ClockDep,
) -> AppointmentOut:
    _limit_writes(factory, clock, user.id)
    now = clock.now()
    with unit_of_work(factory) as db:
        booking.reschedule_by_patient(
            db, patient=user, appointment_id=appointment_id, new_start_at=body.start_at, now=now
        )
        return appointment_out(
            appointments.get_for(db, viewer=user, appointment_id=appointment_id), now
        )
