from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Id, SafeStr, UtcDatetime


class DoctorBrief(BaseModel):
    id: int
    full_name: str
    specialization: str
    timezone: str


class PersonOut(BaseModel):
    id: int
    full_name: str
    timezone: str


class AppointmentOut(BaseModel):
    id: int
    doctor: DoctorBrief
    patient: PersonOut
    start_at: UtcDatetime
    end_at: UtcDatetime
    status: Literal["confirmed", "cancelled"]
    cancel_reason: str | None
    created_at: UtcDatetime
    can_change: bool


class EventOut(BaseModel):
    action: Literal["booked", "cancelled", "rescheduled"]
    actor_name: str
    actor_role: str
    created_at: UtcDatetime
    old_start_at: UtcDatetime | None
    new_start_at: UtcDatetime | None
    reason: str | None


class BookRequest(BaseModel):
    doctor_id: Id
    start_at: UtcDatetime
    idempotency_key: SafeStr = Field(min_length=1, max_length=100)


class RescheduleRequest(BaseModel):
    start_at: UtcDatetime
