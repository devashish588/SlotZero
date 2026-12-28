from datetime import UTC, datetime, timedelta

import pytest

from app.core.clock import FixedClock, SystemClock


def test_fixed_clock_returns_set_instant() -> None:
    at = datetime(2027, 1, 11, 8, 0, tzinfo=UTC)
    assert FixedClock(at).now() == at


def test_fixed_clock_advance() -> None:
    clock = FixedClock(datetime(2027, 1, 11, 8, 0, tzinfo=UTC))
    clock.advance(timedelta(minutes=30))
    assert clock.now() == datetime(2027, 1, 11, 8, 30, tzinfo=UTC)


def test_fixed_clock_set() -> None:
    clock = FixedClock(datetime(2027, 1, 11, 8, 0, tzinfo=UTC))
    clock.set(datetime(2027, 3, 1, 0, 0, tzinfo=UTC))
    assert clock.now() == datetime(2027, 3, 1, 0, 0, tzinfo=UTC)


def test_fixed_clock_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError):
        FixedClock(datetime(2027, 1, 11, 8, 0))


def test_system_clock_is_utc_aware() -> None:
    assert SystemClock().now().tzinfo == UTC
