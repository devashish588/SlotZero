from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.core.errors import AppError
from app.db.models import Appointment, AppointmentEvent, Sandbox, User
from app.services import availability, booking
from tests.factories import (
    CREATED,
    as_auth,
    make_appointment,
    make_block,
    make_doctor,
    make_patient,
)

TUE_10 = datetime(2027, 1, 12, 10, 0, tzinfo=UTC)  # Meera (London, winter) 10:00


@pytest.fixture
def people(db: Session) -> tuple[User, User, User]:
    meera = make_doctor(db)
    asha = make_patient(db)
    sam = make_patient(db, email="sam@test.dev", zone="America/New_York", full_name="Sam Taylor")
    return meera, asha, sam


def book(
    db: Session, clock: FixedClock, patient: User, doctor: User, start: datetime, key: str = "k1"
) -> booking.BookingResult:
    return booking.book(
        db,
        patient=as_auth(patient),
        doctor_id=doctor.id,
        start_at=start,
        idempotency_key=key,
        now=clock.now(),
    )


def code_of(fn) -> str:  # type: ignore[no-untyped-def]
    with pytest.raises(AppError) as caught:
        fn()
    return caught.value.code


def test_book_creates_appointment_and_event(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    result = book(db, clock, asha, meera, TUE_10)
    assert result.created
    appt = result.appointment
    assert (appt.start_at, appt.end_at, appt.status) == (
        TUE_10,
        TUE_10 + timedelta(minutes=30),
        "confirmed",
    )
    events = db.scalars(
        select(AppointmentEvent).where(AppointmentEvent.appointment_id == appt.id)
    ).all()
    assert [(e.action, e.actor_id, e.new_start_at) for e in events] == [("booked", asha.id, TUE_10)]


def test_same_key_same_slot_is_idempotent(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    first = book(db, clock, asha, meera, TUE_10)
    again = book(db, clock, asha, meera, TUE_10)
    assert not again.created and again.appointment.id == first.appointment.id
    assert (
        db.scalar(
            select(Appointment.id).where(Appointment.patient_id == asha.id).limit(2).offset(1)
        )
        is None
    )


def test_same_key_other_slot_is_rejected(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    book(db, clock, asha, meera, TUE_10)
    assert (
        code_of(lambda: book(db, clock, asha, meera, TUE_10 + timedelta(hours=1)))
        == "IDEMPOTENCY_KEY_REUSED"
    )


def test_off_grid_start_is_unavailable(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    assert (
        code_of(lambda: book(db, clock, asha, meera, TUE_10 + timedelta(minutes=5)))
        == "SLOT_UNAVAILABLE"
    )


def test_past_start_is_unavailable_with_message(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    with pytest.raises(AppError) as caught:
        book(db, clock, asha, meera, datetime(2027, 1, 4, 10, tzinfo=UTC))
    assert (caught.value.code, caught.value.message) == (
        "SLOT_UNAVAILABLE",
        "That time has already passed.",
    )


def test_beyond_horizon_is_unavailable(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    far = datetime(2027, 4, 13, 10, tzinfo=UTC)  # a Tuesday 92 days ahead
    assert code_of(lambda: book(db, clock, asha, meera, far)) == "SLOT_UNAVAILABLE"


def test_blocked_time_is_unavailable(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    make_block(db, doctor=meera, start=TUE_10, end=TUE_10 + timedelta(hours=1))
    assert code_of(lambda: book(db, clock, asha, meera, TUE_10)) == "SLOT_UNAVAILABLE"


def test_taken_slot_is_slot_taken(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, sam = people
    book(db, clock, sam, meera, TUE_10, key="sam")
    assert code_of(lambda: book(db, clock, asha, meera, TUE_10)) == "SLOT_TAKEN"


def test_adjacent_booking_allowed(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, sam = people
    book(db, clock, sam, meera, TUE_10, key="sam")
    assert book(db, clock, asha, meera, TUE_10 + timedelta(minutes=30)).created


def test_other_sandbox_doctor_is_404(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    _, asha, _ = people
    sandbox = Sandbox(token_hash="s", created_at=CREATED, expires_at=CREATED + timedelta(days=1))
    db.add(sandbox)
    db.flush()
    hidden = make_doctor(db, email="hidden@test.dev", sandbox_id=sandbox.id)
    assert code_of(lambda: book(db, clock, asha, hidden, TUE_10)) == "NOT_FOUND"


def test_cancel_frees_the_slot(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    appt = book(db, clock, asha, meera, TUE_10).appointment
    cancelled = booking.cancel_by_patient(
        db, patient=as_auth(asha), appointment_id=appt.id, now=clock.now()
    )
    assert cancelled.status == "cancelled" and cancelled.cancelled_by == asha.id
    doctor = availability.load_doctor(db, meera.id)
    assert doctor is not None
    slots = availability.slots_for_doctor_day(
        db, doctor=doctor, local_day=TUE_10.date(), now=clock.now()
    )
    assert TUE_10 in {s.start for s in slots}


def test_cancel_cutoff_boundaries(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    a = make_appointment(db, doctor=meera, patient=asha, start=TUE_10, key="a")
    b = make_appointment(db, doctor=meera, patient=asha, start=TUE_10 + timedelta(hours=1), key="b")
    clock.set(TUE_10 - timedelta(hours=2))
    assert (
        booking.cancel_by_patient(
            db, patient=as_auth(asha), appointment_id=a.id, now=clock.now()
        ).status
        == "cancelled"
    )
    clock.set(b.start_at - timedelta(hours=1, minutes=59))
    with pytest.raises(AppError) as caught:
        booking.cancel_by_patient(db, patient=as_auth(asha), appointment_id=b.id, now=clock.now())
    assert caught.value.code == "CANCEL_WINDOW_CLOSED"
    assert caught.value.message == "Appointments can be cancelled up to 2 hours before they start."


def test_cancel_someone_elses_is_404(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, sam = people
    appt = book(db, clock, sam, meera, TUE_10, key="sam").appointment
    assert (
        code_of(
            lambda: booking.cancel_by_patient(
                db, patient=as_auth(asha), appointment_id=appt.id, now=clock.now()
            )
        )
        == "NOT_FOUND"
    )


def test_cancel_twice(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    appt = book(db, clock, asha, meera, TUE_10).appointment
    booking.cancel_by_patient(db, patient=as_auth(asha), appointment_id=appt.id, now=clock.now())
    assert (
        code_of(
            lambda: booking.cancel_by_patient(
                db, patient=as_auth(asha), appointment_id=appt.id, now=clock.now()
            )
        )
        == "ALREADY_CANCELLED"
    )


def test_reschedule_moves_and_records(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    appt = book(db, clock, asha, meera, TUE_10).appointment
    new = TUE_10 + timedelta(hours=4)
    moved = booking.reschedule_by_patient(
        db, patient=as_auth(asha), appointment_id=appt.id, new_start_at=new, now=clock.now()
    )
    assert (moved.id, moved.start_at, moved.end_at) == (appt.id, new, new + timedelta(minutes=30))
    event = db.scalars(
        select(AppointmentEvent).where(AppointmentEvent.action == "rescheduled")
    ).one()
    assert (event.old_start_at, event.new_start_at) == (TUE_10, new)


def test_reschedule_onto_taken_slot_keeps_original(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, sam = people
    mine = book(db, clock, asha, meera, TUE_10).appointment
    book(db, clock, sam, meera, TUE_10 + timedelta(hours=1), key="sam")
    assert (
        code_of(
            lambda: booking.reschedule_by_patient(
                db,
                patient=as_auth(asha),
                appointment_id=mine.id,
                new_start_at=TUE_10 + timedelta(hours=1),
                now=clock.now(),
            )
        )
        == "SLOT_TAKEN"
    )
    db.refresh(mine)
    assert (mine.start_at, mine.status) == (TUE_10, "confirmed")


def test_reschedule_to_overlapping_own_slot_is_allowed(
    db: Session, clock: FixedClock, people
) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    appt = book(db, clock, asha, meera, TUE_10).appointment
    moved = booking.reschedule_by_patient(
        db,
        patient=as_auth(asha),
        appointment_id=appt.id,
        new_start_at=TUE_10 + timedelta(minutes=30),
        now=clock.now(),
    )
    assert moved.start_at == TUE_10 + timedelta(minutes=30)


def test_reschedule_same_time(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    appt = book(db, clock, asha, meera, TUE_10).appointment
    assert (
        code_of(
            lambda: booking.reschedule_by_patient(
                db,
                patient=as_auth(asha),
                appointment_id=appt.id,
                new_start_at=TUE_10,
                now=clock.now(),
            )
        )
        == "SAME_TIME"
    )


def test_reschedule_inside_two_hours(db: Session, clock: FixedClock, people) -> None:  # type: ignore[no-untyped-def]
    meera, asha, _ = people
    appt = book(db, clock, asha, meera, TUE_10).appointment
    clock.set(TUE_10 - timedelta(hours=1))
    assert (
        code_of(
            lambda: booking.reschedule_by_patient(
                db,
                patient=as_auth(asha),
                appointment_id=appt.id,
                new_start_at=TUE_10 + timedelta(hours=4),
                now=clock.now(),
            )
        )
        == "CHANGE_WINDOW_CLOSED"
    )
