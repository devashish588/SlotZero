from __future__ import annotations

from typing import Literal, cast

from fastapi import APIRouter, Response, status

from app.api.deps import ClockDep, CsrfUser, CurrentUser, Factory
from app.db.engine import unit_of_work
from app.schemas.notifications import MarkReadRequest, NotificationOut, NotificationsResponse
from app.services import notifications

router = APIRouter(tags=["notifications"])


@router.get("/notifications")
def get_notifications(user: CurrentUser, factory: Factory) -> NotificationsResponse:
    with factory() as db:
        unread, rows = notifications.latest(db, user_id=user.id)
    return NotificationsResponse(
        unread=unread,
        items=[
            NotificationOut(
                id=r.notification.id,
                appointment_id=r.event.appointment_id,
                action=cast(Literal["booked", "cancelled", "rescheduled"], r.event.action),
                actor_name=r.actor_name,
                old_start_at=r.event.old_start_at,
                new_start_at=r.event.new_start_at,
                reason=r.event.reason,
                created_at=r.event.created_at,
                read=r.notification.read_at is not None,
            )
            for r in rows
        ],
    )


@router.post("/notifications/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(body: MarkReadRequest, user: CsrfUser, factory: Factory, clock: ClockDep) -> Response:
    with unit_of_work(factory) as db:
        notifications.mark_read(db, user_id=user.id, ids=body.ids, now=clock.now())
    return Response(status_code=status.HTTP_204_NO_CONTENT)
