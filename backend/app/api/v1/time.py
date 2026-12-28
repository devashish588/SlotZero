from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import AfterValidator

from app.api.deps import CurrentUser
from app.core.errors import AppError
from app.domain.zones import transitions
from app.schemas.common import CalendarDate, check_zone
from app.schemas.notifications import TransitionOut
from app.services.availability import day_bounds

router = APIRouter(tags=["time"])
MAX_DAYS = 400


@router.get("/time/transitions")
def get_transitions(
    user: CurrentUser,
    zone: Annotated[str, AfterValidator(check_zone)],
    first: Annotated[CalendarDate, Query(alias="from")],
    last: Annotated[CalendarDate, Query(alias="to")],
) -> list[TransitionOut]:
    """Clock changes in ``zone`` between two local dates, both included."""
    if last < first or (last - first).days > MAX_DAYS:
        raise AppError(422, "INVALID_RANGE", f"Choose a range of up to {MAX_DAYS} days.")
    start, end = day_bounds(first, zone)[0], day_bounds(last, zone)[1]
    return [
        TransitionOut(
            at=t.at,
            date=t.local_after.date().isoformat(),
            local_before=f"{t.local_before:%H:%M}",
            local_after=f"{t.local_after:%H:%M}",
        )
        for t in transitions(zone, start, end)
    ]
