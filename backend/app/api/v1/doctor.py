"""The signed-in doctor's own schedule, calendar and bookings."""

from __future__ import annotations

from datetime import time
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import ClockDep, DoctorUser, DoctorWriter, Factory
from app.api.v1.appointments import appointment_out
from app.db.engine import unit_of_work
from app.db.models import BlockedPeriod
from app.domain.scheduling import TimeRange, WeeklyHours
from app.schemas.appointments import AppointmentOut
from app.schemas.common import CalendarDate, Id
from app.schemas.doctor import (
    BlockOut,
    BlockRequest,
    CalendarResponse,
    DoctorCancelRequest,
    DoctorRescheduleRequest,
    DoctorSettings,
    HoursRange,
)
from app.schemas.doctors import SlotOut, SlotsResponse
from app.services import appointments, booking, schedule
from app.services.availability import slots_for_doctor_day
from app.services.doctors import check_horizon, visible_doctor

router = APIRouter(prefix="/doctor", tags=["doctor"])


def _hours_out(hours: WeeklyHours) -> list[HoursRange]:
    return [
        HoursRange(weekday=day, start=f"{r.start:%H:%M}", end=f"{r.end:%H:%M}")
        for day, ranges in sorted(hours.items())
        for r in ranges
    ]


def _hours_in(ranges: list[HoursRange]) -> WeeklyHours:
    hours: WeeklyHours = {}
    for r in ranges:
        item = TimeRange(time.fromisoformat(r.start), time.fromisoformat(r.end))
        hours.setdefault(r.weekday, []).append(item)
    return hours


def _block_out(block: BlockedPeriod) -> BlockOut:
    return BlockOut(id=block.id, start_at=block.start_at, end_at=block.end_at, label=block.label)


@router.get("/settings")
def get_settings(user: DoctorUser, factory: Factory) -> DoctorSettings:
    with factory() as db:
        current = schedule.get_settings(db, doctor=user)
    return DoctorSettings.model_validate(
        {
            "timezone": current.timezone,
            "consultation_minutes": current.consultation_minutes,
            "hours": _hours_out(current.hours),
        }
    )


@router.put("/settings")
def put_settings(
    body: DoctorSettings, user: DoctorWriter, factory: Factory, clock: ClockDep
) -> DoctorSettings:
    new = schedule.Settings(body.timezone, body.consultation_minutes, _hours_in(body.hours))
    with unit_of_work(factory) as db:
        schedule.update_settings(db, doctor=user, new=new, now=clock.now())
    return get_settings(user, factory)


@router.get("/blocks")
def list_blocks(user: DoctorUser, factory: Factory, clock: ClockDep) -> list[BlockOut]:
    with factory() as db:
        return [_block_out(b) for b in schedule.list_blocks(db, doctor=user, now=clock.now())]


@router.post("/blocks", status_code=status.HTTP_201_CREATED)
def create_block(
    body: BlockRequest, user: DoctorWriter, factory: Factory, clock: ClockDep
) -> BlockOut:
    with unit_of_work(factory) as db:
        block = schedule.create_block(
            db,
            doctor=user,
            start_local=body.start_local,
            end_local=body.end_local,
            label=body.label,
            now=clock.now(),
        )
        return _block_out(block)


@router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_block(block_id: Id, user: DoctorWriter, factory: Factory) -> Response:
    with unit_of_work(factory) as db:
        schedule.delete_block(db, doctor=user, block_id=block_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/calendar")
def get_calendar(
    user: DoctorUser,
    factory: Factory,
    clock: ClockDep,
    first: Annotated[CalendarDate, Query(alias="from")],
    last: Annotated[CalendarDate, Query(alias="to")],
) -> CalendarResponse:
    start, end = schedule.calendar_bounds(first, last, user.timezone)
    with factory() as db:
        rows = appointments.confirmed_between(db, viewer=user, start=start, end=end)
        blocks = schedule.blocks_between(db, doctor=user, start=start, end=end)
        hours = schedule.get_settings(db, doctor=user).hours
        return CalendarResponse(
            timezone=user.timezone,
            hours=_hours_out(hours),
            appointments=[appointment_out(r, clock.now()) for r in rows],
            blocks=[_block_out(b) for b in blocks],
        )


@router.get("/appointments/{appointment_id}/slots")
def get_move_slots(
    appointment_id: Id,
    user: DoctorUser,
    factory: Factory,
    clock: ClockDep,
    day: Annotated[CalendarDate, Query(alias="date")],
) -> SlotsResponse:
    """Open slots this appointment could move to, on one of the doctor's own dates."""
    with factory() as db:
        appt = booking.own_appointment(db, viewer=user, appointment_id=appointment_id)
        check_horizon(user, day, clock.now())
        doctor = visible_doctor(db, viewer=user, doctor_id=user.id)
        doctor = booking.with_booked_length(doctor, appt)
        slots = slots_for_doctor_day(
            db,
            doctor=doctor,
            local_day=day,
            now=clock.now(),
            exclude_appointment_id=appointment_id,
        )
    return SlotsResponse(
        date=day,
        doctor_timezone=doctor.timezone,
        slots=[SlotOut(start_at=s.start, end_at=s.end) for s in slots],
    )


@router.post("/appointments/{appointment_id}/cancel")
def cancel(
    appointment_id: Id,
    body: DoctorCancelRequest,
    user: DoctorWriter,
    factory: Factory,
    clock: ClockDep,
) -> AppointmentOut:
    now = clock.now()
    with unit_of_work(factory) as db:
        booking.cancel_by_doctor(
            db, doctor=user, appointment_id=appointment_id, reason=body.reason, now=now
        )
        row = appointments.get_for(db, viewer=user, appointment_id=appointment_id)
        return appointment_out(row, now)


@router.post("/appointments/{appointment_id}/reschedule")
def reschedule(
    appointment_id: Id,
    body: DoctorRescheduleRequest,
    user: DoctorWriter,
    factory: Factory,
    clock: ClockDep,
) -> AppointmentOut:
    now = clock.now()
    with unit_of_work(factory) as db:
        booking.reschedule_by_doctor(
            db,
            doctor=user,
            appointment_id=appointment_id,
            new_start_at=body.start_at,
            reason=body.reason,
            now=now,
        )
        row = appointments.get_for(db, viewer=user, appointment_id=appointment_id)
        return appointment_out(row, now)
