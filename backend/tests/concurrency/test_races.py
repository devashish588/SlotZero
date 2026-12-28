"""The brief's hardest rule under real concurrency: many patients, one slot, one winner.

Each worker uses its own connection and transaction, released together by a barrier.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import FixedClock
from app.core.config import Settings
from app.core.errors import AppError
from app.db.engine import make_sessionmaker, unit_of_work
from app.db.models import Appointment, AppointmentEvent, User
from app.domain.scheduling import TimeRange
from app.services import booking, schedule
from app.services.auth import AuthUser
from tests.factories import as_auth, make_appointment, make_doctor, make_patient

SLOT = datetime(2027, 1, 12, 10, 0, tzinfo=UTC)  # Tue 10:00 London, an open slot
N = 50


def run_parallel[T](n: int, fn: Callable[[int], T]) -> list[T | Exception]:
    barrier = threading.Barrier(n)
    results: list[T | Exception] = [RuntimeError("not run")] * n

    def worker(i: int) -> None:
        barrier.wait()
        try:
            results[i] = fn(i)
        except Exception as exc:  # collected and asserted on by the caller
            results[i] = exc

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    return results


@pytest.fixture
def wide_factory(
    test_settings: Settings, session_factory: sessionmaker[Session]
) -> Iterator[sessionmaker[Session]]:
    # Its own pool, wide enough that every worker holds a real connection at once.
    engine: Engine = create_engine(test_settings.database_url, pool_size=N + 5, max_overflow=0)
    yield make_sessionmaker(engine)
    engine.dispose()


def setup_people(db: Session, n: int) -> tuple[int, list[AuthUser]]:
    meera = make_doctor(db)
    patients = [
        as_auth(make_patient(db, email=f"p{i}@test.dev", full_name=f"Patient {i}"))
        for i in range(n)
    ]
    db.commit()
    return meera.id, patients


def confirmed_count(db: Session, doctor_id: int) -> int:
    return (
        db.scalar(
            select(func.count()).where(
                Appointment.doctor_id == doctor_id, Appointment.status == "confirmed"
            )
        )
        or 0
    )


def test_fifty_patients_one_slot_full_path(
    db: Session, clock: FixedClock, wide_factory: sessionmaker[Session]
) -> None:
    doctor_id, patients = setup_people(db, N)

    def attempt(i: int) -> int:
        with unit_of_work(wide_factory) as session:
            result = booking.book(
                session,
                patient=patients[i],
                doctor_id=doctor_id,
                start_at=SLOT,
                idempotency_key=f"race-{i}",
                now=clock.now(),
            )
            return result.appointment.id

    results = run_parallel(N, attempt)

    winners = [r for r in results if isinstance(r, int)]
    losers = [r for r in results if isinstance(r, AppError)]
    assert len(winners) == 1
    assert len(losers) == N - 1
    assert {e.code for e in losers} == {"SLOT_TAKEN"}
    assert confirmed_count(db, doctor_id) == 1


def test_database_alone_rejects_overlaps(db: Session, wide_factory: sessionmaker[Session]) -> None:
    """No lock, no re-check: raw inserts. The exclusion constraint alone keeps one."""
    doctor_id, patients = setup_people(db, N)
    engine = wide_factory.kw["bind"]

    def insert(i: int) -> str:
        with engine.begin() as conn:
            conn.execute(text("SET LOCAL deadlock_timeout = '20ms'"))  # default 1s is slow here
            conn.execute(
                text(
                    "INSERT INTO appointments (doctor_id, patient_id, start_at, end_at, status, "
                    "idempotency_key, created_at, updated_at) VALUES "
                    "(:d, :p, :s, :e, 'confirmed', :k, now(), now())"
                ),
                {
                    "d": doctor_id,
                    "p": patients[i].id,
                    "s": SLOT + timedelta(minutes=i % 3 * 10),  # overlapping, not identical
                    "e": SLOT + timedelta(minutes=30 + i % 3 * 10),
                    "k": f"raw-{i}",
                },
            )
        return "ok"

    results = run_parallel(N, insert)

    assert results.count("ok") == 1
    # Unserialized inserts can also deadlock on the constraint's index: Postgres then aborts
    # losers with 40P01 instead of 23P01. Either way the database keeps exactly one row.
    # (The booking service takes the doctor's lock first, so it never reaches this.)
    errors = [r for r in results if isinstance(r, DBAPIError)]
    assert len(errors) == N - 1
    assert {getattr(e.orig, "sqlstate", None) for e in errors} <= {"23P01", "40P01"}
    assert confirmed_count(db, doctor_id) == 1


def test_same_idempotency_key_ten_times(
    db: Session, clock: FixedClock, wide_factory: sessionmaker[Session]
) -> None:
    doctor_id, patients = setup_people(db, 1)
    asha = patients[0]

    def attempt(_: int) -> tuple[int, bool]:
        with unit_of_work(wide_factory) as session:
            result = booking.book(
                session,
                patient=asha,
                doctor_id=doctor_id,
                start_at=SLOT,
                idempotency_key="double-click",
                now=clock.now(),
            )
            return result.appointment.id, result.created

    results = run_parallel(10, attempt)

    assert all(isinstance(r, tuple) for r in results), results
    ids = {r[0] for r in results if isinstance(r, tuple)}
    created = [r for r in results if isinstance(r, tuple) and r[1]]
    assert len(ids) == 1 and len(created) == 1
    assert confirmed_count(db, doctor_id) == 1


def test_bookings_racing_an_hours_change_never_end_up_outside_hours(
    db: Session, clock: FixedClock, wide_factory: sessionmaker[Session]
) -> None:
    """The doctor closes Tuesday mornings while 20 patients book Tuesday morning slots."""
    doctor_id, patients = setup_people(db, 20)
    meera_user = db.get(User, doctor_id)
    assert meera_user is not None
    meera = as_auth(meera_user)
    afternoons = {d: [TimeRange(time(13, 0), time(17, 0))] for d in range(5)}

    def attempt(i: int) -> str:
        with unit_of_work(wide_factory) as session:
            if i == 0:
                new = schedule.Settings("Europe/London", 30, afternoons)
                schedule.update_settings(session, doctor=meera, new=new, now=clock.now())
                return "hours saved"
            booking.book(
                session,
                patient=patients[i],
                doctor_id=doctor_id,
                start_at=SLOT.replace(hour=9) + timedelta(minutes=30 * (i % 6)),
                idempotency_key=f"mix-{i}",
                now=clock.now(),
            )
            return "booked"

    results = run_parallel(20, attempt)

    saved, booked = results[0] == "hours saved", results.count("booked")
    assert all(isinstance(r, str | AppError) for r in results), results
    # Either the change went first and nobody got a morning, or bookings won and it was refused.
    assert saved == (booked == 0)
    assert confirmed_count(db, doctor_id) == booked


@pytest.mark.parametrize(
    ("zone", "minutes"), [("America/New_York", 30), ("Europe/London", 60)], ids=["zone", "length"]
)
def test_booking_that_waits_for_a_settings_change_uses_the_new_settings(
    db: Session, clock: FixedClock, wide_factory: sessionmaker[Session], zone: str, minutes: int
) -> None:
    doctor_id, patients = setup_people(db, 1)
    meera = as_auth(db.get_one(User, doctor_id))
    weekdays = {d: [TimeRange(time(9, 0), time(17, 0))] for d in range(5)}
    outcome: list[object] = []

    def book_it() -> None:
        try:
            with unit_of_work(wide_factory) as session:
                appt = booking.book(
                    session,
                    patient=patients[0],
                    doctor_id=doctor_id,
                    start_at=SLOT,  # 10:00 London, 05:00 New York
                    idempotency_key="waits",
                    now=clock.now(),
                ).appointment
                outcome.append(appt.end_at - appt.start_at)
        except AppError as exc:
            outcome.append(exc.code)

    with unit_of_work(wide_factory) as holder:
        new = schedule.Settings(zone, minutes, weekdays)
        schedule.update_settings(holder, doctor=meera, new=new, now=clock.now())
        thread = threading.Thread(target=book_it)
        thread.start()
        wait_for_blocked_lock(db)
    thread.join(timeout=20)

    assert outcome == (["SLOT_UNAVAILABLE"] if minutes == 30 else [timedelta(minutes=60)])


def wait_for_blocked_lock(db: Session) -> None:
    for _ in range(200):
        waiting = db.scalar(
            text("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted")
        )
        if waiting:
            return
        threading.Event().wait(0.02)
    raise AssertionError("nobody waited for the doctor's lock")


@pytest.mark.parametrize("move", [False, True], ids=["book", "move"])
def test_a_booking_waits_for_a_block_and_then_respects_it(
    db: Session, clock: FixedClock, wide_factory: sessionmaker[Session], move: bool
) -> None:
    doctor_id, patients = setup_people(db, 1)
    meera_user = db.get_one(User, doctor_id)
    meera = as_auth(meera_user)
    existing = make_appointment(
        db,
        doctor=meera_user,
        patient=db.get_one(User, patients[0].id),
        start=SLOT + timedelta(days=1),
    )
    db.commit()
    codes: list[str] = []

    def act() -> None:
        try:
            with unit_of_work(wide_factory) as session:
                if move:
                    booking.reschedule_by_patient(
                        session,
                        patient=patients[0],
                        appointment_id=existing.id,
                        new_start_at=SLOT,
                        now=clock.now(),
                    )
                else:
                    booking.book(
                        session,
                        patient=patients[0],
                        doctor_id=doctor_id,
                        start_at=SLOT,
                        idempotency_key="b",
                        now=clock.now(),
                    )
                codes.append("ok")
        except AppError as exc:
            codes.append(exc.code)

    with unit_of_work(wide_factory) as holder:
        schedule.create_block(
            holder,
            doctor=meera,
            start_local=datetime(2027, 1, 12, 9),
            end_local=datetime(2027, 1, 12, 12),
            label="",
            now=clock.now(),
        )
        thread = threading.Thread(target=act)
        thread.start()
        wait_for_blocked_lock(db)
    thread.join(timeout=20)
    assert codes == ["SLOT_UNAVAILABLE"]


def test_one_patient_cannot_win_two_doctors_at_once(
    db: Session, clock: FixedClock, wide_factory: sessionmaker[Session]
) -> None:
    _, patients = setup_people(db, 1)
    doctors = [make_doctor(db, email=f"d{i}@test.dev").id for i in range(10)]
    db.commit()

    def attempt(i: int) -> str:
        with unit_of_work(wide_factory) as session:
            booking.book(
                session,
                patient=patients[0],
                doctor_id=doctors[i],
                start_at=SLOT,
                idempotency_key=f"d{i}",
                now=clock.now(),
            )
            return "ok"

    results = run_parallel(10, attempt)
    assert results.count("ok") == 1
    assert {r.code for r in results if isinstance(r, AppError)} == {"PATIENT_BUSY"}


def test_a_cancel_and_a_move_of_the_same_booking_cannot_both_win(
    db: Session, wide_factory: sessionmaker[Session], clock: FixedClock
) -> None:
    """Whichever change goes first, the history tells one consistent story."""
    doctor_id, [asha] = setup_people(db, 1)
    with unit_of_work(wide_factory) as session:
        appt_id = booking.book(
            session,
            patient=asha,
            doctor_id=doctor_id,
            start_at=SLOT,
            idempotency_key="k",
            now=clock.now(),
        ).appointment.id

    def change(i: int) -> str:
        with unit_of_work(wide_factory) as session:
            if i % 2:
                booking.cancel_by_patient(
                    session, patient=asha, appointment_id=appt_id, now=clock.now()
                )
                return "cancelled"
            booking.reschedule_by_patient(
                session,
                patient=asha,
                appointment_id=appt_id,
                new_start_at=SLOT + timedelta(minutes=30 * (i + 1)),
                now=clock.now(),
            )
            return "moved"

    results = run_parallel(8, change)
    assert results.count("cancelled") == 1
    refused = [r for r in results if isinstance(r, Exception)]
    assert all(isinstance(r, AppError) and r.status in (404, 409) for r in refused), refused
    db.expire_all()
    appt = db.get(Appointment, appt_id)
    assert appt is not None and appt.status == "cancelled"
    actions = list(
        db.scalars(
            select(AppointmentEvent.action)
            .where(AppointmentEvent.appointment_id == appt_id)
            .order_by(AppointmentEvent.id)
        )
    )
    assert len(actions) == 2 + results.count("moved")
    assert actions[-1] == "cancelled", "nothing may move a cancelled booking"
