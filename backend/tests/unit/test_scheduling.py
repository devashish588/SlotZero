from datetime import UTC, date, datetime, time, timedelta

import pytest

from app.domain.scheduling import (
    Interval,
    ScheduleError,
    TimeRange,
    WeeklyHours,
    generate_slots,
    hours_contain,
    overlaps,
    validate_weekly_hours,
)
from app.domain.zones import to_zone

MONDAY = date(2027, 1, 11)  # winter: London == UTC
BEFORE = datetime(2027, 1, 10, 12, 0, tzinfo=UTC)
SPLIT: WeeklyHours = {
    0: [TimeRange(time(9, 0), time(12, 0)), TimeRange(time(13, 0), time(17, 0))],
}


def utc(h: int, m: int = 0, day: date = MONDAY) -> datetime:
    return datetime(day.year, day.month, day.day, h, m, tzinfo=UTC)


def local_starts(slots: list, zone: str) -> list[str]:  # type: ignore[type-arg]
    return [to_zone(s.start, zone).strftime("%H:%M") for s in slots]


def test_split_shift_30min() -> None:
    slots = generate_slots(
        local_day=MONDAY, zone="Europe/London", hours=SPLIT, duration_min=30, busy=[], now=BEFORE
    )
    assert len(slots) == 14
    assert slots[0].start == utc(9)
    assert all(not (12 <= s.start.hour < 13) for s in slots)


def test_slot_must_fit_inside_range() -> None:
    hours: WeeklyHours = {0: [TimeRange(time(9, 0), time(10, 45))]}
    slots = generate_slots(
        local_day=MONDAY, zone="Europe/London", hours=hours, duration_min=60, busy=[], now=BEFORE
    )
    assert [s.start for s in slots] == [utc(9)]


def test_adjacent_busy_allowed() -> None:
    busy = [Interval(utc(10), utc(10, 30))]
    starts = local_starts(
        generate_slots(
            local_day=MONDAY,
            zone="Europe/London",
            hours=SPLIT,
            duration_min=30,
            busy=busy,
            now=BEFORE,
        ),
        "Europe/London",
    )
    assert "09:30" in starts and "10:30" in starts
    assert "10:00" not in starts


def test_blocked_interval_removes_slots() -> None:
    busy = [Interval(utc(13), utc(15))]
    starts = local_starts(
        generate_slots(
            local_day=MONDAY,
            zone="Europe/London",
            hours=SPLIT,
            duration_min=30,
            busy=busy,
            now=BEFORE,
        ),
        "Europe/London",
    )
    assert not any("13:00" <= s <= "14:30" for s in starts)
    assert "15:00" in starts


def test_past_slots_hidden() -> None:
    slots = generate_slots(
        local_day=MONDAY,
        zone="Europe/London",
        hours=SPLIT,
        duration_min=30,
        busy=[],
        now=utc(10, 10),
    )
    assert slots[0].start == utc(10, 30)


def test_day_off_returns_empty() -> None:
    sunday = MONDAY + timedelta(days=6)
    assert (
        generate_slots(
            local_day=sunday,
            zone="Europe/London",
            hours=SPLIT,
            duration_min=30,
            busy=[],
            now=BEFORE,
        )
        == []
    )


def test_duration_must_be_allowed() -> None:
    with pytest.raises(ScheduleError):
        generate_slots(
            local_day=MONDAY,
            zone="Europe/London",
            hours=SPLIT,
            duration_min=45,
            busy=[],
            now=BEFORE,
        )


def test_kolkata_doctor_slots_are_utc_instants() -> None:
    slots = generate_slots(
        local_day=MONDAY, zone="Asia/Kolkata", hours=SPLIT, duration_min=60, busy=[], now=BEFORE
    )
    assert slots[0].start == datetime(2027, 1, 11, 3, 30, tzinfo=UTC)


def test_london_gap_day_skips_missing_hour() -> None:
    gap_day = date(2027, 3, 28)  # Sunday; 01:00-01:59 doesn't exist in London
    hours: WeeklyHours = {6: [TimeRange(time(0, 30), time(3, 0))]}
    slots = generate_slots(
        local_day=gap_day,
        zone="Europe/London",
        hours=hours,
        duration_min=30,
        busy=[],
        now=datetime(2027, 3, 27, tzinfo=UTC),
    )
    assert local_starts(slots, "Europe/London") == ["02:00", "02:30"]
    assert all(s.end - s.start == timedelta(minutes=30) for s in slots)


def test_new_york_fold_day_skips_ambiguous_hour() -> None:
    fold_day = date(2027, 11, 7)  # Sunday; 01:00-01:59 happens twice in New York
    hours: WeeklyHours = {6: [TimeRange(time(0, 30), time(3, 0))]}
    slots = generate_slots(
        local_day=fold_day,
        zone="America/New_York",
        hours=hours,
        duration_min=30,
        busy=[],
        now=datetime(2027, 11, 6, tzinfo=UTC),
    )
    starts = local_starts(slots, "America/New_York")
    assert starts == ["02:00", "02:30"]


def test_validate_overlap_rejected() -> None:
    with pytest.raises(ScheduleError):
        validate_weekly_hours(
            {0: [TimeRange(time(9, 0), time(12, 0)), TimeRange(time(11, 0), time(13, 0))]}
        )


def test_validate_touching_ok_and_sorted() -> None:
    result = validate_weekly_hours(
        {0: [TimeRange(time(12, 0), time(13, 0)), TimeRange(time(9, 0), time(12, 0))]}
    )
    assert result[0] == [TimeRange(time(9, 0), time(12, 0)), TimeRange(time(12, 0), time(13, 0))]


def test_validate_start_after_end_rejected() -> None:
    with pytest.raises(ScheduleError):
        validate_weekly_hours({0: [TimeRange(time(12, 0), time(9, 0))]})


def test_validate_bad_weekday_rejected() -> None:
    with pytest.raises(ScheduleError):
        validate_weekly_hours({7: [TimeRange(time(9, 0), time(12, 0))]})


def test_overlaps_is_half_open() -> None:
    a = Interval(utc(10), utc(10, 30))
    assert not overlaps(a, Interval(utc(10, 30), utc(11)))
    assert overlaps(a, Interval(utc(10, 15), utc(10, 45)))


def test_interval_rejects_empty_or_naive() -> None:
    with pytest.raises(ValueError):
        Interval(utc(10), utc(10))
    with pytest.raises(ValueError):
        Interval(datetime(2027, 1, 11, 10), datetime(2027, 1, 11, 11))


def test_hours_contain() -> None:
    zone = "Europe/London"
    assert hours_contain(zone=zone, hours=SPLIT, interval=Interval(utc(9), utc(9, 30)))
    assert not hours_contain(zone=zone, hours=SPLIT, interval=Interval(utc(11, 45), utc(12, 15)))
    late = Interval(utc(23, 30), utc(0, 30, MONDAY + timedelta(days=1)))
    assert not hours_contain(
        zone=zone, hours={0: [TimeRange(time(0, 0), time(23, 59))]}, interval=late
    )
