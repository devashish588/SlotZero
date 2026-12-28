"""Strict conversion between wall-clock times and UTC instants.

Only the three IANA zones the brief allows are accepted. Wall times that don't exist
(spring-forward gap) or happen twice (autumn fold) are rejected rather than guessed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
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


@dataclass(frozen=True)
class Transition:
    """One clock change: at ``at`` the wall clock jumps from local_before to local_after."""

    at: datetime
    before_offset_minutes: int
    after_offset_minutes: int
    local_before: datetime
    local_after: datetime


def transitions(zone: str, start: datetime, end: datetime) -> list[Transition]:
    """Clock changes with ``start <= at < end``, found from IANA data."""
    tz = _zone(zone)

    def offset(instant: datetime) -> timedelta:
        return instant.astimezone(tz).utcoffset() or timedelta(0)

    found: list[Transition] = []
    # Begin one second early so a change exactly at ``start`` is seen.
    low = start.astimezone(UTC).replace(microsecond=0) - timedelta(seconds=1)
    last = end.astimezone(UTC).replace(microsecond=0) - timedelta(seconds=1)
    while low < last:
        high = min(low + timedelta(days=1), last)
        if offset(low) != offset(high):
            before, after = low, high
            while after - before > timedelta(seconds=1):
                middle = before + timedelta(seconds=(after - before).total_seconds() // 2)
                if offset(middle) == offset(low):
                    before = middle
                else:
                    after = middle
            old, new = offset(before), offset(after)
            wall = after.replace(tzinfo=None)
            found.append(
                Transition(
                    at=after,
                    before_offset_minutes=int(old.total_seconds() // 60),
                    after_offset_minutes=int(new.total_seconds() // 60),
                    local_before=wall + old,
                    local_after=wall + new,
                )
            )
        low = high
    return found
