"""What the assistant can do. Every tool acts as the signed-in patient, through the same
services as the rest of the app.

Read tools only read. Propose tools run the real booking code and then always roll back, so
every rule is checked but nothing the model does can change an appointment (ADR-016).
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.db.engine import BUSY_MESSAGE, is_busy
from app.db.models import Appointment
from app.domain.zones import to_zone
from app.schemas.assistant import Proposal
from app.schemas.common import CalendarDate, Id, SafeStr, UtcDatetime
from app.services import appointments, booking, doctors
from app.services.auth import AuthUser

Text = Annotated[SafeStr, StringConstraints(max_length=80)]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchDoctors(_Input):
    name: Text | None
    specialization: Text | None
    available_on: CalendarDate | None


class GetOpenSlots(_Input):
    doctor_id: Id
    date: CalendarDate


class ListMyAppointments(_Input):
    when: Literal["upcoming", "past"]


class ProposeBooking(_Input):
    doctor_id: Id
    start_at: UtcDatetime


class ProposeCancel(_Input):
    appointment_id: Id


class ProposeReschedule(_Input):
    appointment_id: Id
    new_start_at: UtcDatetime


def _tool(name: str, description: str, /, **properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
    }


def _optional(kind: dict[str, Any], description: str) -> dict[str, Any]:
    return {"anyOf": [kind, {"type": "null"}], "description": description}


_STRING: dict[str, Any] = {"type": "string"}
_DATE: dict[str, Any] = {"type": "string", "format": "date"}
_INSTANT = {
    "type": "string",
    "description": "A start_at copied exactly from get_open_slots, such as 2027-01-12T10:00:00Z.",
}
_DOCTOR_ID = {"type": "integer", "description": "An id from search_doctors."}
_APPOINTMENT_ID = {"type": "integer", "description": "An id from list_my_appointments."}

TOOLS: list[dict[str, Any]] = [
    _tool(
        "search_doctors",
        "Find doctors the patient can book, with each one's next open time. Use null to leave a "
        "filter out. Search by specialization with a short word from it, such as 'general' for a "
        "GP or 'derma' for skin problems.",
        name=_optional(_STRING, "Part of the doctor's name."),
        specialization=_optional(_STRING, "Part of the specialization."),
        available_on=_optional(_DATE, "Only doctors with open times on this date, patient's zone."),
    ),
    _tool(
        "get_open_slots",
        "List a doctor's open times on one date in the patient's zone. Always call this before "
        "proposing a time.",
        doctor_id=_DOCTOR_ID,
        date=_DATE,
    ),
    _tool(
        "list_my_appointments",
        "List the patient's own appointments.",
        when={"type": "string", "enum": ["upcoming", "past"]},
    ),
    _tool(
        "propose_booking",
        "Check a time and show the patient a card to confirm it. This does not book anything.",
        doctor_id=_DOCTOR_ID,
        start_at=_INSTANT,
    ),
    _tool(
        "propose_cancel",
        "Show the patient a card to confirm cancelling. This does not cancel anything.",
        appointment_id=_APPOINTMENT_ID,
    ),
    _tool(
        "propose_reschedule",
        "Check a new time and show the patient a card to confirm moving an appointment. This does "
        "not move anything.",
        appointment_id=_APPOINTMENT_ID,
        new_start_at=_INSTANT,
    ),
]


@dataclass(frozen=True)
class ToolOutcome:
    content: str
    is_error: bool = False


@dataclass
class Toolbox:
    factory: sessionmaker[Session]
    patient: AuthUser
    now: datetime
    proposals: list[Proposal] = field(default_factory=list)

    def run(self, name: str, raw: object) -> ToolOutcome:
        """Never raises for bad input or a refused action: the model gets told and can adapt."""
        handlers: dict[str, tuple[type[_Input], Callable[[Any], object]]] = {
            "search_doctors": (SearchDoctors, self._search),
            "get_open_slots": (GetOpenSlots, self._slots),
            "list_my_appointments": (ListMyAppointments, self._list),
            "propose_booking": (ProposeBooking, self._propose_booking),
            "propose_cancel": (ProposeCancel, self._propose_cancel),
            "propose_reschedule": (ProposeReschedule, self._propose_reschedule),
        }
        if name not in handlers:
            return ToolOutcome(f"There is no tool called {name}.", is_error=True)
        model, handler = handlers[name]
        try:
            return ToolOutcome(json.dumps(handler(model.model_validate(raw)), ensure_ascii=False))
        except ValidationError as exc:
            problems = "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()
            )
            return ToolOutcome(f"Invalid input. {problems}", is_error=True)
        except AppError as exc:
            return ToolOutcome(exc.message, is_error=True)
        except OperationalError as exc:
            if not is_busy(exc):
                raise
            return ToolOutcome(BUSY_MESSAGE, is_error=True)

    def _local(self, instant: datetime, zone: str) -> str:
        local = to_zone(instant, zone)
        return f"{local:%a} {local.day} {local:%b %Y %H:%M}"

    def _search(self, i: SearchDoctors) -> object:
        with self.factory() as db:
            rows = doctors.search(
                db,
                viewer=self.patient,
                name=i.name or "",
                specialization=i.specialization or "",
                available_on=i.available_on,
                now=self.now,
            )
        return {
            "doctors": [
                {
                    "doctor_id": r.doctor.id,
                    "name": r.doctor.full_name,
                    "specialization": r.doctor.specialization,
                    "zone": r.doctor.timezone,
                    "minutes": r.doctor.consultation_minutes,
                    "next_open_time": self._local(r.next_available, self.patient.timezone)
                    if r.next_available
                    else None,
                }
                for r in rows
            ]
        }

    def _slots(self, i: GetOpenSlots) -> object:
        with self.factory() as db:
            doctor = doctors.visible_doctor(db, viewer=self.patient, doctor_id=i.doctor_id)
            slots = doctors.open_slots(
                db, viewer=self.patient, doctor=doctor, day=i.date, now=self.now
            )
        return {
            "slots": [
                {
                    "start_at": f"{s.start:%Y-%m-%dT%H:%M:%SZ}",
                    "patient_time": self._local(s.start, self.patient.timezone),
                    "doctor_time": self._local(s.start, doctor.timezone),
                }
                for s in slots
            ]
        }

    def _list(self, i: ListMyAppointments) -> object:
        with self.factory() as db:
            rows = appointments.list_for(db, viewer=self.patient, when=i.when, now=self.now)
        return {
            "appointments": [
                {
                    "appointment_id": r.appointment.id,
                    "doctor_id": r.doctor.id,
                    "doctor": r.doctor.full_name,
                    "status": r.appointment.status,
                    "patient_time": self._local(r.appointment.start_at, self.patient.timezone),
                }
                for r in rows[:20]
            ]
        }

    def _dry_run(
        self,
        kind: Literal["book", "cancel", "reschedule"],
        act: Callable[[Session], Appointment],
        current: Callable[[Session], datetime] | None = None,
    ) -> object:
        """Run the real action, describe the result, and roll it back. Never commits."""
        db = self.factory()
        try:
            current_start = current(db) if current else None
            appt = act(db)
            row = appointments.get_for(db, viewer=self.patient, appointment_id=appt.id)
            proposal = Proposal(
                kind=kind,
                doctor_id=row.doctor.id,
                doctor_name=row.doctor.full_name,
                doctor_timezone=row.doctor.timezone,
                appointment_id=None if kind == "book" else appt.id,
                start_at=appt.start_at,
                end_at=appt.end_at,
                current_start_at=current_start,
            )
        finally:
            db.rollback()
            db.close()
        self.proposals.append(proposal)
        return {
            "status": "A confirmation card is now shown. Nothing happens until the patient clicks.",
            "patient_time": self._local(proposal.start_at, self.patient.timezone),
        }

    def _propose_booking(self, i: ProposeBooking) -> object:
        return self._dry_run(
            "book",
            lambda db: (
                booking.book(
                    db,
                    patient=self.patient,
                    doctor_id=i.doctor_id,
                    start_at=i.start_at,
                    idempotency_key=f"dry-run-{secrets.token_hex(8)}",
                    now=self.now,
                ).appointment
            ),
        )

    def _propose_cancel(self, i: ProposeCancel) -> object:
        return self._dry_run(
            "cancel",
            lambda db: booking.cancel_by_patient(
                db, patient=self.patient, appointment_id=i.appointment_id, now=self.now
            ),
        )

    def _propose_reschedule(self, i: ProposeReschedule) -> object:
        return self._dry_run(
            "reschedule",
            lambda db: booking.reschedule_by_patient(
                db,
                patient=self.patient,
                appointment_id=i.appointment_id,
                new_start_at=i.new_start_at,
                now=self.now,
            ),
            current=lambda db: (
                booking.own_appointment(
                    db, viewer=self.patient, appointment_id=i.appointment_id
                ).start_at
            ),
        )
