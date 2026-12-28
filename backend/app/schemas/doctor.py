from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.domain.policies import CANCEL_REASON_MAX, CANCEL_REASON_MIN
from app.domain.zones import ALLOWED_ZONES, is_allowed_zone
from app.schemas.appointments import AppointmentOut
from app.schemas.common import LocalDatetime, UtcDatetime, storable

ClockTime = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


def _zone(value: str) -> str:
    if not is_allowed_zone(value):
        raise ValueError(f"choose one of {', '.join(ALLOWED_ZONES)}")
    return value


class HoursRange(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start: ClockTime
    end: ClockTime


class DoctorSettings(BaseModel):
    timezone: Annotated[str, AfterValidator(_zone)]
    consultation_minutes: Literal[15, 30, 60]
    hours: list[HoursRange] = Field(max_length=70)


class BlockRequest(BaseModel):
    """Wall-clock times in the doctor's zone; an offset or "Z" is rejected."""

    start_local: LocalDatetime
    end_local: LocalDatetime
    label: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=80),
        AfterValidator(storable),
    ] = ""


class BlockOut(BaseModel):
    id: int
    start_at: UtcDatetime
    end_at: UtcDatetime
    label: str


class CalendarResponse(BaseModel):
    timezone: str
    hours: list[HoursRange]
    appointments: list[AppointmentOut]
    blocks: list[BlockOut]


# Trim first, then measure: "  a  " is one character.
Reason = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=CANCEL_REASON_MIN, max_length=CANCEL_REASON_MAX
    ),
    AfterValidator(storable),
]


class DoctorCancelRequest(BaseModel):
    reason: Reason


class DoctorRescheduleRequest(BaseModel):
    start_at: UtcDatetime
    reason: Reason
