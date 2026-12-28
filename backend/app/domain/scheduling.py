"""Pure slot generation and weekly-hours rules. No database, no HTTP."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from app.domain.zones import LocalTimeError, local_to_utc, to_zone

DURATIONS: tuple[int, ...] = (15, 30, 60)


class ScheduleError(ValueError):
    pass


@dataclass(frozen=True, order=True)
class TimeRange:
    start: time
    end: time


WeeklyHours = dict[int, list[TimeRange]]  # 0 = Monday ... 6 = Sunday


def _require_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Instants must be timezone-aware")
    return value.astimezone(UTC)


@dataclass(frozen=True)
class Interval:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "start", _require_utc(self.start))
        object.__setattr__(self, "end", _require_utc(self.end))
        if self.start >= self.end:
            raise ValueError("An interval must end after it starts")


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime


def overlaps(a: Interval, b: Interval) -> bool:
    """Half-open overlap: 10:00-10:30 and 10:30-11:00 do not overlap."""
    return a.start < b.end and a.end > b.start


_WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def validate_weekly_hours(hours: WeeklyHours) -> WeeklyHours:
    """Return a sorted copy, or raise ScheduleError with a plain-language reason."""
    result: WeeklyHours = {}
    for weekday, ranges in hours.items():
        if weekday not in range(7):
            raise ScheduleError("Weekday must be between 0 (Monday) and 6 (Sunday).")
        name = _WEEKDAY_NAMES[weekday]
        ordered = sorted(ranges)
        for item in ordered:
            if item.start >= item.end:
                raise ScheduleError(f"On {name}, each range must end after it starts.")
        for previous, current in zip(ordered, ordered[1:], strict=False):
            if previous.end > current.start:
                raise ScheduleError(f"Working-hour ranges overlap on {name}.")
        result[weekday] = ordered
    return result


def generate_slots(
    *,
    local_day: date,
    zone: str,
    hours: WeeklyHours,
    duration_min: int,
    busy: Sequence[Interval],
    now: datetime,
) -> list[Slot]:
    """Open slots for one doctor-local calendar day.

    Walks each working range in ``duration_min`` steps of wall-clock time. A slot is
    skipped when its start or end doesn't exist or is ambiguous (DST), when its real
    length differs from the duration, when it starts at or before ``now``, or when it
    overlaps a busy interval (appointments and blocked periods).
    """
    if duration_min not in DURATIONS:
        raise ScheduleError("Appointment length must be 15, 30 or 60 minutes.")
    now_utc = _require_utc(now)
    step = timedelta(minutes=duration_min)
    slots: list[Slot] = []
    for item in sorted(hours.get(local_day.weekday(), [])):
        cursor = datetime.combine(local_day, item.start)
        range_end = datetime.combine(local_day, item.end)
        while cursor + step <= range_end:
            try:
                start = local_to_utc(cursor, zone)
                end = local_to_utc(cursor + step, zone)
            except LocalTimeError:
                cursor += step
                continue
            if end - start == step and start > now_utc:
                candidate = Interval(start, end)
                if not any(overlaps(candidate, b) for b in busy):
                    slots.append(Slot(start, end))
            cursor += step
    return slots


def hours_contain(*, zone: str, hours: WeeklyHours, interval: Interval) -> bool:
    """True when the interval sits entirely inside one working range on one local day."""
    start_local = to_zone(interval.start, zone)
    end_local = to_zone(interval.end, zone)
    if start_local.date() != end_local.date():
        return False
    start_clock, end_clock = start_local.time(), end_local.time()
    return any(
        item.start <= start_clock and end_clock <= item.end
        for item in hours.get(start_local.weekday(), [])
    )
