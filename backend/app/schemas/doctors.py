from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.schemas.common import UtcDatetime


class DoctorSummary(BaseModel):
    id: int
    full_name: str
    specialization: str
    bio: str
    timezone: str
    consultation_minutes: int
    next_available: UtcDatetime | None
    available_count: int | None


class SlotOut(BaseModel):
    start_at: UtcDatetime
    end_at: UtcDatetime


class SlotsResponse(BaseModel):
    date: date
    doctor_timezone: str
    slots: list[SlotOut]
