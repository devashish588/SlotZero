"""Behaviour carried over from v1's test suite that no other v2 test covered."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db.engine import lock_doctor, unit_of_work
from app.db.models import Appointment, AppointmentEvent
from app.services import booking
from tests.conftest import signup
from tests.factories import as_auth, make_appointment, make_doctor, make_patient

TUE_10 = datetime(2027, 1, 12, 10, 0, tzinfo=UTC)


def test_a_failed_history_write_undoes_the_booking(
    db: Session, session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    meera, asha = make_doctor(db), make_patient(db)
    db.commit()

    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("history unavailable")

    monkeypatch.setattr(booking, "_event", broken)
    with pytest.raises(RuntimeError), unit_of_work(session_factory) as session:
        booking.book(
            session,
            patient=as_auth(asha),
            doctor_id=meera.id,
            start_at=TUE_10,
            idempotency_key="k",
            now=TUE_10 - timedelta(days=1),
        )
    for table in (Appointment, AppointmentEvent):
        assert db.scalar(select(func.count()).select_from(table)) == 0


@pytest.mark.parametrize("change", ["cancel", "move"])
def test_a_failed_history_write_undoes_a_change(
    db: Session,
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    asha = make_patient(db)
    appt_id = make_appointment(db, doctor=make_doctor(db), patient=asha, start=TUE_10).id
    patient = as_auth(asha)
    db.commit()

    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("history unavailable")

    monkeypatch.setattr(booking, "_event", broken)
    now = TUE_10 - timedelta(days=1)
    with pytest.raises(RuntimeError), unit_of_work(session_factory) as session:
        if change == "cancel":
            booking.cancel_by_patient(session, patient=patient, appointment_id=appt_id, now=now)
        else:
            booking.reschedule_by_patient(
                session,
                patient=patient,
                appointment_id=appt_id,
                new_start_at=TUE_10 + timedelta(hours=1),
                now=now,
            )
    db.expire_all()
    appt = db.get(Appointment, appt_id)
    assert appt is not None and (appt.status, appt.start_at) == ("confirmed", TUE_10)


def test_the_database_rejects_moving_onto_another_booking(db: Session) -> None:
    meera, asha = make_doctor(db), make_patient(db)
    sam = make_patient(db, email="sam@test.dev", full_name="Sam")
    make_appointment(db, doctor=meera, patient=asha, start=TUE_10)
    other = make_appointment(db, doctor=meera, patient=sam, start=TUE_10 + timedelta(hours=1))
    with pytest.raises(IntegrityError) as caught:
        db.execute(
            text("UPDATE appointments SET start_at = :s, end_at = :e WHERE id = :id"),
            {"s": TUE_10, "e": TUE_10 + timedelta(minutes=30), "id": other.id},
        )
    assert getattr(caught.value.orig, "sqlstate", None) == "23P01"


def test_a_stuck_lock_answers_busy_instead_of_hanging(
    client: TestClient,
    db: Session,
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.db.engine.LOCK_TIMEOUT_MS", 200)
    doctor_id = make_doctor(db).id
    db.commit()
    csrf = signup(client)
    body = {"doctor_id": doctor_id, "start_at": "2027-01-12T10:00:00Z", "idempotency_key": "k"}
    with unit_of_work(session_factory) as holder:
        lock_doctor(holder, doctor_id)
        response = client.post("/api/v1/appointments", json=body, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "BUSY"
    retry = client.post("/api/v1/appointments", json=body, headers={"X-CSRF-Token": csrf})
    assert retry.status_code == 201


@contextmanager
def count_queries(engine: Engine) -> Iterator[list[str]]:
    seen: list[str] = []
    mine = threading.get_ident()

    def record(_c: object, _cur: object, sql: str, *_: object) -> None:
        if threading.get_ident() == mine:
            seen.append(sql)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", record)


def test_search_cost_does_not_grow_with_doctors(
    db: Session, session_factory: sessionmaker[Session], engine: Engine
) -> None:
    from app.services import doctors

    asha = as_auth(make_patient(db))
    for i in range(6):
        make_doctor(db, email=f"d{i}@test.dev", hours={} if i % 2 else None)
    db.commit()
    now = TUE_10 - timedelta(days=1)
    with session_factory() as session, count_queries(engine) as seen:
        found = doctors.search(
            session, viewer=asha, name="", specialization="", available_on=now.date(), now=now
        )
    assert len(found) == 3
    assert len(seen) <= 5, seen
