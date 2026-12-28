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
    enforce_rate_limit,
)
from app.core.errors import AppError
from app.schemas.assistant import AssistantRequest, AssistantResponse, AssistantStatus
from app.services import assistant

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
    for key, limit, window in (
        (f"assistant:{user.id}", 20, timedelta(hours=1)),
        ("assistant:everyone", settings.assistant_daily_limit, timedelta(days=1)),
    ):
        enforce_rate_limit(factory, clock, key=key, limit=limit, window=window)
    answer = assistant.ask(
        _client(request, settings.anthropic_api_key),
        factory,
        patient=user,
        conversation_id=body.conversation_id,
        text=body.message,
        now=clock.now(),
    )
    return AssistantResponse(
        conversation_id=answer.conversation_id, reply=answer.reply, proposals=answer.proposals
    )
