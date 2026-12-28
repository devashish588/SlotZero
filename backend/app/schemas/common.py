"""Shared schema types."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, NaiveDatetime, PlainSerializer

from app.domain.zones import ALLOWED_ZONES, is_allowed_zone


def check_zone(value: str) -> str:
    if not is_allowed_zone(value):
        raise ValueError(f"choose one of {', '.join(ALLOWED_ZONES)}")
    return value


def storable(value: str) -> str:
    """Reject text Postgres can't hold (NUL, lone surrogates) before it reaches the database."""
    if "\x00" in value:
        raise ValueError("contains a character that isn't allowed")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("contains a character that isn't allowed") from exc
    return value


# Use for every free-text field that comes from a client.
SafeStr = Annotated[str, AfterValidator(storable)]


def _sane_year[D: (date, datetime)](value: D) -> D:
    """Keep dates far from the limits where time-zone arithmetic overflows."""
    if not 2000 <= value.year <= 2199:
        raise ValueError("choose a year between 2000 and 2199")
    return value


# Every id that comes from a client: Postgres bigint, or it is refused before the query.
Id = Annotated[int, Field(ge=1, le=2**63 - 1)]
CalendarDate = Annotated[date, AfterValidator(_sane_year)]
LocalDatetime = Annotated[NaiveDatetime, AfterValidator(_sane_year)]


def _to_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


def _iso_z(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


# Aware datetimes only (naive input → 422), always serialized as UTC with "Z".
UtcDatetime = Annotated[
    AwareDatetime,
    AfterValidator(_sane_year),
    AfterValidator(_to_utc),
    PlainSerializer(_iso_z, return_type=str, when_used="json"),
]


class ConflictOut(BaseModel):
    id: int
    patient_name: str
    start_at: UtcDatetime
    end_at: UtcDatetime


class ErrorDetail(BaseModel):
    code: str
    message: str
    conflicts: list[ConflictOut] | None = None


class ErrorBody(BaseModel):
    error: ErrorDetail
