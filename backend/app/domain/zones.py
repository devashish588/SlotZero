"""Strict conversion between wall-clock times and UTC instants.

Only the three IANA zones the brief allows are accepted. Wall times that don't exist
(spring-forward gap) or happen twice (autumn fold) are rejected rather than guessed.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from zoneinfo import ZoneInfo

ALLOWED_ZONES: tuple[str, ...] = ("Asia/Kolkata", "Europe/London", "America/New_York")

LocalTimeKind = Literal["nonexistent", "ambiguous"]


class LocalTimeError(ValueError):
    def __init__(self, kind: LocalTimeKind, local: datetime, zone: str) -> None:
        self.kind: LocalTimeKind = kind
        self.local = local
        self.zone = zone
        when = local.strftime("%Y-%m-%d %H:%M")
        if kind == "nonexistent":
            message = f"{when} doesn't exist in {zone}: clocks skip that hour for daylight saving."
        else:
            message = f"{when} happens twice in {zone} because clocks go back. Choose another time."
        super().__init__(message)


def is_allowed_zone(name: str) -> bool:
    return name in ALLOWED_ZONES


def _zone(name: str) -> ZoneInfo:
    if not is_allowed_zone(name):
        raise ValueError(f"Unsupported time zone {name!r}. Use one of {', '.join(ALLOWED_ZONES)}.")
    return ZoneInfo(name)


def local_to_utc(local: datetime, zone: str) -> datetime:
    """Convert a naive wall-clock time in ``zone`` to an aware UTC instant."""
    if local.tzinfo is not None:
        raise ValueError("Expected a wall-clock time without time-zone information")
    tz = _zone(zone)
    candidates: set[datetime] = set()
    for fold in (0, 1):
        instant = local.replace(tzinfo=tz, fold=fold).astimezone(UTC)
        if instant.astimezone(tz).replace(tzinfo=None) == local:
            candidates.add(instant)
    if not candidates:
        raise LocalTimeError("nonexistent", local, zone)
    if len(candidates) > 1:
        raise LocalTimeError("ambiguous", local, zone)
    return candidates.pop()


def to_zone(instant: datetime, zone: str) -> datetime:
    """Show an aware instant as wall-clock time in ``zone`` (still aware)."""
    if instant.tzinfo is None:
        raise ValueError("Expected a timezone-aware instant")
    return instant.astimezone(_zone(zone))
