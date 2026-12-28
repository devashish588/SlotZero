"""The "Ask SlotZero" assistant: a tool loop over the Claude Messages API, hosted here so that
tools run with the patient's own permissions and changes always wait for a person."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from time import monotonic
from typing import Any

import anthropic
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.db.engine import unit_of_work
from app.db.models import AssistantConversation
from app.domain.zones import to_zone
from app.schemas.assistant import Proposal
from app.services.assistant_tools import TOOLS, Toolbox
from app.services.auth import AuthUser

log = logging.getLogger(__name__)

MODEL = "claude-opus-5-6"
MAX_CALLS = 8
MAX_SECONDS = 55  # for the whole turn; stays inside a 60-second function limit
MAX_STORED_MESSAGES = 200

# Frozen: anything that varies here would defeat prompt caching. Time and zone go in _context.
SYSTEM = """\
You are the booking assistant inside SlotZero, a demo website for doctor appointments. You help \
the signed-in patient find a doctor and book, move or cancel their own appointments.

How changes work: you cannot change anything yourself. The propose_ tools check a change and show \
the patient a card with a Confirm button. After proposing, tell them in one sentence what the card \
is for and that it takes effect when they confirm. Never say something is booked, moved or \
cancelled. If you need to know whether they confirmed, look with list_my_appointments.

Finding times: work out dates like "next Tuesday" in the patient's zone from the current time you \
are given. Get times only from get_open_slots, and never guess one. If the request leaves one good \
choice, propose it. If several times fit, offer up to three and ask. If nothing fits, say so and \
offer the nearest open times.

Tell the patient times in their own zone, and add the doctor's time when the zones differ.

You are not a clinician. Don't give medical advice or judge symptoms; help them book someone \
suitable. If they describe an emergency, tell them to contact their local emergency services now.

Keep replies short and plain, without headings or tables. For anything unrelated to appointments, \
say briefly what you can help with."""


@dataclass(frozen=True)
class Answer:
    conversation_id: int
    reply: str
    proposals: list[Proposal]


def make_client(api_key: str) -> anthropic.Anthropic:
    # No automatic retries: they can sleep for as long as the API asks, past our deadline.
    return anthropic.Anthropic(api_key=api_key, timeout=MAX_SECONDS, max_retries=0)


def _no_answer(message: str) -> AppError:
    return AppError(502, "ASSISTANT_NO_ANSWER", message)


def _context(patient: AuthUser, now: datetime) -> dict[str, Any]:
    local = to_zone(now, patient.timezone)
    return {
        "role": "system",
        "content": (
            f"The patient is in {patient.timezone}. "
            f"Their local time is {local:%A} {local.day} {local:%B %Y, %H:%M}."
        ),
    }


def load(
    factory: sessionmaker[Session], *, patient: AuthUser, conversation_id: int | None
) -> list[dict[str, Any]]:
    if conversation_id is None:
        return []
    with factory() as db:
        messages: list[dict[str, Any]] | None = db.scalar(
            select(AssistantConversation.messages).where(
                AssistantConversation.id == conversation_id,
                AssistantConversation.user_id == patient.id,
            )
        )
    if messages is None:
        raise AppError(404, "NOT_FOUND", "Conversation not found.")
    if len(messages) >= MAX_STORED_MESSAGES:
        raise AppError(409, "CONVERSATION_FULL", "This chat is getting long. Start a new one.")
    return messages


def _save(
    factory: sessionmaker[Session],
    *,
    patient: AuthUser,
    conversation_id: int | None,
    before: int,
    messages: list[dict[str, Any]],
    now: datetime,
) -> int:
    with unit_of_work(factory) as db:
        if conversation_id is None:
            row = AssistantConversation(
                user_id=patient.id, messages=messages, created_at=now, updated_at=now
            )
            db.add(row)
            db.flush()
            return row.id
        # Only append to the history this turn started from; a second tab may have moved on.
        saved: int | None = db.scalar(
            update(AssistantConversation)
            .where(
                AssistantConversation.id == conversation_id,
                func.json_array_length(AssistantConversation.messages) == before,
            )
            .values(messages=messages, updated_at=now)
            .returning(AssistantConversation.id)
        )
        if saved is None:
            raise AppError(409, "CONVERSATION_BUSY", "Wait for the previous reply, then try again.")
        return saved


def _call(client: Any, messages: list[dict[str, Any]], *, timeout: float) -> Any:
    try:
        return client.beta.messages.create(
            model=MODEL,
            max_tokens=16_000,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
            output_config={"effort": "medium"},
            cache_control={"type": "ephemeral"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            timeout=timeout,
        )
    except anthropic.RateLimitError as exc:
        log.warning("assistant: rate limited by the API")
        raise AppError(
            503, "ASSISTANT_BUSY", "The assistant is busy. Try again in a minute."
        ) from exc
    except anthropic.APIStatusError as exc:
        # The request id identifies the failure to Anthropic; patient text is never logged.
        log.error("assistant: API error %s, request %s", exc.status_code, exc.request_id)
        raise AppError(
            503, "ASSISTANT_UNAVAILABLE", "The assistant isn't available right now."
        ) from exc
    except anthropic.APIConnectionError as exc:
        log.error("assistant: could not reach the API")
        raise AppError(
            503, "ASSISTANT_UNAVAILABLE", "The assistant isn't available right now."
        ) from exc


def ask(
    client: Any,
    factory: sessionmaker[Session],
    *,
    patient: AuthUser,
    conversation_id: int | None,
    history: list[dict[str, Any]],
    text: str,
    now: datetime,
) -> Answer:
    """One patient message in, one reply out. A turn that fails is not saved."""
    messages = [*history, {"role": "user", "content": text}, _context(patient, now)]
    tools = Toolbox(factory, patient, now)
    deadline = monotonic() + MAX_SECONDS
    schema_retries = 1

    for _ in range(MAX_CALLS):
        left = deadline - monotonic()
        if left <= 0:
            break
        response = _call(client, messages, timeout=left)
        reason = response.stop_reason
        if reason == "schema_enforcement_failed" and schema_retries:
            schema_retries -= 1
            continue
        if reason not in ("end_turn", "tool_use"):
            log.warning("assistant: stopped early (%s)", reason)
            if reason == "refusal":
                raise _no_answer("I can't help with that one. Try asking about appointments.")
            raise _no_answer("I couldn't finish that. Try asking in a different way.")
        messages.append(
            {"role": "assistant", "content": [b.to_dict(mode="json") for b in response.content]}
        )
        if reason == "end_turn":
            reply = "\n\n".join(b.text for b in response.content if b.type == "text").strip()
            saved_id = _save(
                factory,
                patient=patient,
                conversation_id=conversation_id,
                before=len(history),
                messages=messages,
                now=now,
            )
            fallback = "Please check the card below." if tools.proposals else "Sorry, say again?"
            return Answer(saved_id, reply or fallback, tools.proposals)
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            outcome = tools.run(block.name, block.input)
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": outcome.content,
                    "is_error": outcome.is_error,
                }
            )
        messages.append({"role": "user", "content": results})
    raise _no_answer("That took too many steps. Try asking for one thing at a time.")
