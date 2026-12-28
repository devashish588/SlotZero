"""Fixed-window rate limits stored in Postgres (serverless instances share no memory).

``hit`` counts inside the caller's session; callers run it in its own short transaction
and commit even when it raises, so failed requests still count.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import AppError

TOO_MANY = "Too many attempts. Try again in a few minutes."
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def window_start(now: datetime, window: timedelta) -> datetime:
    elapsed = (now - _EPOCH) // window
    return _EPOCH + elapsed * window


def hit(
    db: Session,
    *,
    key: str,
    limit: int,
    window: timedelta,
    now: datetime,
    message: str = TOO_MANY,
) -> None:
    count = db.execute(
        text(
            "INSERT INTO rate_limits (key, window_start, count) VALUES (:key, :start, 1) "
            "ON CONFLICT (key, window_start) DO UPDATE SET count = rate_limits.count + 1 "
            "RETURNING count"
        ),
        {"key": key, "start": window_start(now, window)},
    ).scalar_one()
    if count > limit:
        raise AppError(429, "RATE_LIMITED", message)


def check(db: Session, *, key: str, limit: int, window: timedelta, now: datetime) -> None:
    """Raise if ``key`` already reached ``limit`` in this window, without counting a hit."""
    count = db.execute(
        text("SELECT count FROM rate_limits WHERE key = :key AND window_start = :start"),
        {"key": key, "start": window_start(now, window)},
    ).scalar()
    if count is not None and count >= limit:
        raise AppError(429, "RATE_LIMITED", TOO_MANY)
