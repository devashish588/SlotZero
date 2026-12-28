from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import ClockDep, Factory, PatientUser
from app.db.models import Appointment
from app.schemas.common import CalendarDate, Id, SafeStr
from app.schemas.doctors import DoctorSummary, SlotOut, SlotsResponse
from app.services import booking, doctors
from app.services.availability import DoctorRow

router = APIRouter(tags=["doctors"])


def _summary(
    doctor: DoctorRow, next_available: datetime | None = None, count: int | None = None
) -> DoctorSummary:
    return DoctorSummary(
        id=doctor.id,
        full_name=doctor.full_name,
        specialization=doctor.specialization,
        bio=doctor.bio,
        timezone=doctor.timezone,
        consultation_minutes=doctor.consultation_minutes,
        next_available=next_available,
        available_count=count,
    )


@router.get("/doctors")
def list_doctors(
    user: PatientUser,
    factory: Factory,
    clock: ClockDep,
    name: Annotated[SafeStr, Query(max_length=80)] = "",
    specialization: Annotated[SafeStr, Query(max_length=80)] = "",
    available_on: CalendarDate | None = None,
) -> list[DoctorSummary]:
    with factory() as db:
        rows = doctors.search(
            db,
            viewer=user,
            name=name,
            specialization=specialization,
            available_on=available_on,
            now=clock.now(),
        )
    return [_summary(r.doctor, r.next_available, r.available_count) for r in rows]


@router.get("/doctors/{doctor_id}")
def get_doctor(doctor_id: Id, user: PatientUser, factory: Factory) -> DoctorSummary:
    with factory() as db:
        doctor = doctors.visible_doctor(db, viewer=user, doctor_id=doctor_id)
    return _summary(doctor)


@router.get("/doctors/{doctor_id}/slots")
def get_slots(
    doctor_id: Id,
    user: PatientUser,
    factory: Factory,
    clock: ClockDep,
    date_: Annotated[CalendarDate, Query(alias="date")],
    exclude_appointment_id: Id | None = None,
) -> SlotsResponse:
    with factory() as db:
        doctor = doctors.visible_doctor(db, viewer=user, doctor_id=doctor_id)
        exclude = None
        if exclude_appointment_id is not None:
            # Only the caller's own confirmed appointment with this doctor can be excluded.
            moving = db.scalar(
                select(Appointment).where(
                    Appointment.id == exclude_appointment_id,
                    Appointment.patient_id == user.id,
                    Appointment.doctor_id == doctor_id,
                    Appointment.status == "confirmed",
                )
            )
            if moving is not None:
                exclude, doctor = moving.id, booking.with_booked_length(doctor, moving)
        slots = doctors.open_slots(
            db,
            viewer=user,
            doctor=doctor,
            day=date_,
            now=clock.now(),
            exclude_appointment_id=exclude,
        )
    return SlotsResponse(
        date=date_,
        doctor_timezone=doctor.timezone,
        slots=[SlotOut(start_at=s.start, end_at=s.end) for s in slots],
    )
