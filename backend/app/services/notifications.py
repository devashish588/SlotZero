"""In-app notifications. Each points at an appointment event, so its times are shown in the
reader's own zone rather than frozen into a sentence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models import AppointmentEvent, Notification, User

LATEST = 30


@dataclass(frozen=True)
class NotificationRow:
    notification: Notification
    event: AppointmentEvent
    actor_name: str


def latest(db: Session, *, user_id: int) -> tuple[int, list[NotificationRow]]:
    """Unread count and the newest notifications."""
    unread = db.scalar(
        select(func.count()).where(Notification.user_id == user_id, Notification.read_at.is_(None))
    )
    rows = db.execute(
        select(Notification, AppointmentEvent, User.full_name)
        .join(AppointmentEvent, AppointmentEvent.id == Notification.event_id)
        .join(User, User.id == AppointmentEvent.actor_id)
        .where(Notification.user_id == user_id)
        .order_by(Notification.id.desc())
        .limit(LATEST)
    ).all()
    return unread or 0, [NotificationRow(n, e, name) for n, e, name in rows]


def mark_read(db: Session, *, user_id: int, ids: list[int] | None, now: datetime) -> None:
    query = update(Notification).where(
        Notification.user_id == user_id, Notification.read_at.is_(None)
    )
    if ids is not None:
        query = query.where(Notification.id.in_(ids))
    db.execute(query.values(read_at=now))
