from datetime import UTC, datetime

import pytest

from app.domain.zones import ALLOWED_ZONES, LocalTimeError, is_allowed_zone, local_to_utc, to_zone


def test_allowed_zones_are_exactly_the_three() -> None:
    assert ALLOWED_ZONES == ("Asia/Kolkata", "Europe/London", "America/New_York")
    assert is_allowed_zone("Europe/London")
    assert not is_allowed_zone("UTC")


def test_london_winter_matches_brief_cover_example() -> None:
    instant = local_to_utc(datetime(2027, 1, 18, 10, 0), "Europe/London")
    assert instant == datetime(2027, 1, 18, 10, 0, tzinfo=UTC)
    assert to_zone(instant, "Asia/Kolkata").strftime("%H:%M") == "15:30"
    assert to_zone(instant, "America/New_York").strftime("%H:%M") == "05:00"


def test_london_summer() -> None:
    assert local_to_utc(datetime(2027, 7, 1, 10, 0), "Europe/London") == datetime(
        2027, 7, 1, 9, 0, tzinfo=UTC
    )


def test_london_gap_rejected() -> None:
    with pytest.raises(LocalTimeError) as exc:
        local_to_utc(datetime(2027, 3, 28, 1, 30), "Europe/London")
    assert exc.value.kind == "nonexistent"


def test_london_fold_rejected() -> None:
    with pytest.raises(LocalTimeError) as exc:
        local_to_utc(datetime(2027, 10, 31, 1, 30), "Europe/London")
    assert exc.value.kind == "ambiguous"


def test_new_york_gap_rejected() -> None:
    with pytest.raises(LocalTimeError) as exc:
        local_to_utc(datetime(2027, 3, 14, 2, 30), "America/New_York")
    assert exc.value.kind == "nonexistent"


def test_new_york_fold_rejected() -> None:
    with pytest.raises(LocalTimeError) as exc:
        local_to_utc(datetime(2027, 11, 7, 1, 30), "America/New_York")
    assert exc.value.kind == "ambiguous"


def test_kolkata_has_no_dst() -> None:
    assert local_to_utc(datetime(2027, 3, 28, 1, 30), "Asia/Kolkata") == datetime(
        2027, 3, 27, 20, 0, tzinfo=UTC
    )


def test_disallowed_zone() -> None:
    with pytest.raises(ValueError):
        local_to_utc(datetime(2027, 1, 18, 10, 0), "UTC")


def test_aware_input_rejected() -> None:
    with pytest.raises(ValueError):
        local_to_utc(datetime(2027, 1, 18, 10, 0, tzinfo=UTC), "Europe/London")


def test_to_zone_rejects_naive_instant() -> None:
    with pytest.raises(ValueError):
        to_zone(datetime(2027, 1, 18, 10, 0), "Europe/London")
