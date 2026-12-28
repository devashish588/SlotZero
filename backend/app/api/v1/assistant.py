from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Request

from app.api.deps import (
    ClockDep,
    Factory,
    PatientUser,
    PatientWriter,
    SettingsDep,
    client_ip,
    enforce_rate_limit,
)
from app.core.errors import AppError
from app.schemas.assistant import AssistantRequest, AssistantResponse, AssistantStatus
from app.services import assistant

HOUR, DAY = timedelta(hours=1), timedelta(days=1)
router = APIRouter(prefix="/assistant", tags=["assistant"])


def _client(request: Request, api_key: str) -> Any:
    state = request.app.state
    if getattr(state, "assistant_client", None) is None:
        state.assistant_client = assistant.make_client(api_key)
    return state.assistant_client


@router.get("/status")
def status(user: PatientUser, settings: SettingsDep) -> AssistantStatus:
    return AssistantStatus(available=settings.anthropic_api_key is not None)


@router.post("/messages")
def send(
    body: AssistantRequest,
    request: Request,
    user: PatientWriter,
    factory: Factory,
    clock: ClockDep,
    settings: SettingsDep,
) -> AssistantResponse:
    if settings.anthropic_api_key is None:
        raise AppError(503, "ASSISTANT_UNAVAILABLE", "The assistant isn't available right now.")
    address = client_ip(request)  # accounts are free, so a person's own limit isn't enough
    for key, limit, window, message in (
        (f"assistant:{user.id}", 20, HOUR, "You've sent a lot of messages. Try again in an hour."),
        (f"assistant-ip:{address}", 30, HOUR, "You've sent a lot of messages. Try again later."),
        (
            f"assistant-ip-day:{address}",
            60,
            DAY,
            "You've used today's messages. Come back tomorrow.",
        ),
    ):
        enforce_rate_limit(factory, clock, key=key, limit=limit, window=window, message=message)
    history = assistant.load(factory, patient=user, conversation_id=body.conversation_id)
    # The shared budget is spent only on requests that really reach the model.
    enforce_rate_limit(
        factory,
        clock,
        key="assistant:everyone",
        limit=settings.assistant_daily_limit,
        window=DAY,
        message="The assistant has reached its limit for today. You can still book from the menu.",
    )
    answer = assistant.ask(
        _client(request, settings.anthropic_api_key),
        factory,
        patient=user,
        conversation_id=body.conversation_id,
        history=history,
        text=body.message,
        now=clock.now(),
    )
    return AssistantResponse(
        conversation_id=answer.conversation_id, reply=answer.reply, proposals=answer.proposals
    )
