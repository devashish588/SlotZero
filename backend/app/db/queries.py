"""Small read helpers shared by services and scripts."""

from __future__ import annotations

from collections.abc import Iterable

from app.db.models import WeeklyHour
from app.domain.scheduling import TimeRange, WeeklyHours


def hours_for(rows: Iterable[WeeklyHour]) -> WeeklyHours:
    hours: WeeklyHours = {}
    for row in rows:
        hours.setdefault(row.weekday, []).append(TimeRange(row.start_local, row.end_local))
    for ranges in hours.values():
        ranges.sort()
    return hours


def weekly_hour_rows(doctor_id: int, hours: WeeklyHours) -> list[WeeklyHour]:
    return [
        WeeklyHour(doctor_id=doctor_id, weekday=day, start_local=r.start, end_local=r.end)
        for day, ranges in sorted(hours.items())
        for r in ranges
    ]
