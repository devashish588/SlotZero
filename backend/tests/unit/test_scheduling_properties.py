"""Property tests: whatever the hours and busy times, generated slots are always valid."""

from datetime import UTC, date, datetime, time, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from app.domain.scheduling import (
    DURATIONS,
    Interval,
    TimeRange,
    WeeklyHours,
    generate_slots,
    hours_contain,
    overlaps,
)
from app.domain.zones import ALLOWED_ZONES

quarter_hours = st.integers(min_value=0, max_value=95).map(lambda q: time(q // 4, (q % 4) * 15))


@st.composite
def day_hours(draw: st.DrawFn) -> list[TimeRange]:
    marks = sorted(set(draw(st.lists(quarter_hours, min_size=2, max_size=8))))
    ranges = [TimeRange(a, b) for a, b in zip(marks[::2], marks[1::2], strict=False) if a < b]
    return ranges


@st.composite
def busy_intervals(draw: st.DrawFn, day: date) -> list[Interval]:
    base = datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(hours=14)
    items = []
    for _ in range(draw(st.integers(0, 6))):
        offset = draw(st.integers(0, 60 * 52))
        length = draw(st.integers(1, 240))
        start = base + timedelta(minutes=offset)
        items.append(Interval(start, start + timedelta(minutes=length)))
    return items


@settings(max_examples=200, deadline=None)
@given(
    day=st.dates(min_value=date(2027, 1, 1), max_value=date(2028, 12, 31)),
    zone=st.sampled_from(ALLOWED_ZONES),
    duration=st.sampled_from(DURATIONS),
    data=st.data(),
)
def test_generated_slots_are_always_valid(
    day: date, zone: str, duration: int, data: st.DataObject
) -> None:
    hours: WeeklyHours = {day.weekday(): data.draw(day_hours())}
    busy = data.draw(busy_intervals(day))
    now = datetime(day.year, day.month, day.day, tzinfo=UTC) + timedelta(
        minutes=data.draw(st.integers(-48 * 60, 48 * 60))
    )

    slots = generate_slots(
        local_day=day, zone=zone, hours=hours, duration_min=duration, busy=busy, now=now
    )

    for slot in slots:
        interval = Interval(slot.start, slot.end)
        assert slot.end - slot.start == timedelta(minutes=duration)
        assert hours_contain(zone=zone, hours=hours, interval=interval)
        assert not any(overlaps(interval, b) for b in busy)
        assert slot.start > now
    for first, second in zip(slots, slots[1:], strict=False):
        assert first.end <= second.start
