from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.core.errors import AppError
from app.services.rate_limit import hit

WINDOW = timedelta(minutes=15)


def test_limit_allows_up_to_n_then_429(db: Session, clock: FixedClock) -> None:
    for _ in range(10):
        hit(db, key="login:1.2.3.4", limit=10, window=WINDOW, now=clock.now())
    with pytest.raises(AppError) as caught:
        hit(db, key="login:1.2.3.4", limit=10, window=WINDOW, now=clock.now())
    assert (caught.value.status, caught.value.code) == (429, "RATE_LIMITED")


def test_new_window_resets(db: Session, clock: FixedClock) -> None:
    for _ in range(10):
        hit(db, key="k", limit=10, window=WINDOW, now=clock.now())
    hit(db, key="k", limit=10, window=WINDOW, now=clock.now() + WINDOW)


def test_keys_are_independent(db: Session, clock: FixedClock) -> None:
    for _ in range(3):
        hit(db, key="a", limit=3, window=WINDOW, now=clock.now())
    hit(db, key="b", limit=3, window=WINDOW, now=clock.now())


def test_check_raises_at_limit_without_counting(db: Session, clock: FixedClock) -> None:
    from app.services.rate_limit import check

    for _ in range(3):
        hit(db, key="c", limit=10, window=WINDOW, now=clock.now())
    check(db, key="c", limit=4, window=WINDOW, now=clock.now())
    with pytest.raises(AppError):
        check(db, key="c", limit=3, window=WINDOW, now=clock.now())
    check(db, key="unused", limit=1, window=WINDOW, now=clock.now())
