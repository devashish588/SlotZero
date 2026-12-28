from datetime import UTC, datetime

import pytest

from app.domain.zones import transitions


def utc(*parts: int) -> datetime:
    return datetime(*parts, tzinfo=UTC)  # type: ignore[arg-type]


def test_london_2027_has_both_changes_at_the_exact_instant() -> None:
    found = transitions("Europe/London", utc(2027, 1, 1), utc(2028, 1, 1))
    assert [t.at for t in found] == [utc(2027, 3, 28, 1), utc(2027, 10, 31, 1)]
    spring, autumn = found
    assert (spring.before_offset_minutes, spring.after_offset_minutes) == (0, 60)
    assert (f"{spring.local_before:%H:%M}", f"{spring.local_after:%H:%M}") == ("01:00", "02:00")
    assert (f"{autumn.local_before:%H:%M}", f"{autumn.local_after:%H:%M}") == ("02:00", "01:00")


def test_new_york_changes_on_different_dates() -> None:
    found = transitions("America/New_York", utc(2027, 1, 1), utc(2028, 1, 1))
    assert [t.at for t in found] == [utc(2027, 3, 14, 7), utc(2027, 11, 7, 6)]


def test_kolkata_never_changes() -> None:
    assert transitions("Asia/Kolkata", utc(2027, 1, 1), utc(2028, 1, 1)) == []


def test_range_is_half_open() -> None:
    at = utc(2027, 3, 28, 1)
    assert transitions("Europe/London", utc(2027, 3, 20), at) == []
    assert [t.at for t in transitions("Europe/London", at, utc(2027, 3, 29))] == [at]


def test_other_zones_are_refused() -> None:
    with pytest.raises(ValueError, match="Unsupported"):
        transitions("Europe/Paris", utc(2027, 1, 1), utc(2027, 2, 1))
