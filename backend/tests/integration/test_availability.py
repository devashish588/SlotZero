from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.domain.zones import to_zone
from app.services import availability
from tests.factories import make_appointment, make_block, make_doctor, make_patient

MON = date(2027, 1, 11)


def utc(day: int, h: int, m: int = 0) -> datetime:
    return datetime(2027, 1, day, h, m, tzinfo=UTC)


def starts(slots: list[availability.Slot], zone: str) -> list[str]:
    return [to_zone(s.start, zone).strftime("%a %H:%M") for s in slots]


def test_busy_includes_confirmed_and_blocks_not_cancelled(db: Session) -> None:
    meera, asha = make_doctor(db), make_patient(db)
    make_appointment(db, doctor=meera, patient=asha, start=utc(11, 10))
    make_appointment(db, doctor=meera, patient=asha, start=utc(11, 11), status="cancelled")
    make_block(db, doctor=meera, start=utc(11, 13), end=utc(11, 14))
    busy = availability.busy_intervals(db, doctor_id=meera.id, start=utc(11, 0), end=utc(12, 0))
    assert sorted((b.start, b.end) for b in busy) == [
        (utc(11, 10), utc(11, 10, 30)),
        (utc(11, 13), utc(11, 14)),
    ]


def test_exclude_appointment_frees_its_time(db: Session) -> None:
    meera, asha = make_doctor(db), make_patient(db)
    appt = make_appointment(db, doctor=meera, patient=asha, start=utc(11, 10))
    busy = availability.busy_intervals(
        db, doctor_id=meera.id, start=utc(11, 0), end=utc(12, 0), exclude_appointment_id=appt.id
    )
    assert busy == []


def test_slots_for_doctor_day_skip_booked(db: Session, clock: FixedClock) -> None:
    meera, asha = make_doctor(db), make_patient(db)
    make_appointment(db, doctor=meera, patient=asha, start=utc(11, 10))
    doctor = availability.load_doctor(db, meera.id)
    assert doctor is not None
    slots = availability.slots_for_doctor_day(db, doctor=doctor, local_day=MON, now=clock.now())
    names = starts(slots, "Europe/London")
    assert "Mon 10:00" not in names
    assert {"Mon 09:30", "Mon 10:30"} <= set(names)


def test_kolkata_patient_day_spans_two_new_york_days(db: Session, clock: FixedClock) -> None:
    alex = make_doctor(db, email="alex@test.dev", zone="America/New_York", full_name="Dr. Alex")
    doctor = availability.load_doctor(db, alex.id)
    assert doctor is not None
    slots = availability.slots_for_patient_day(
        db,
        doctor=doctor,
        patient_zone="Asia/Kolkata",
        patient_day=date(2027, 1, 12),
        now=clock.now(),
    )
    ny = starts(slots, "America/New_York")
    monday = [f"Mon {h:02d}:{m:02d}" for h in range(13, 17) for m in (0, 30)][1:]
    tuesday = [f"Tue {h:02d}:{m:02d}" for h in range(9, 12) for m in (0, 30)] + ["Tue 13:00"]
    assert ny == monday + tuesday
    assert all(to_zone(s.start, "Asia/Kolkata").date() == date(2027, 1, 12) for s in slots)
    assert [s.start for s in slots] == sorted({s.start for s in slots})


def test_patient_day_in_past_returns_empty(db: Session, clock: FixedClock) -> None:
    meera = make_doctor(db)
    doctor = availability.load_doctor(db, meera.id)
    assert doctor is not None
    past = MON - timedelta(days=7)
    assert (
        availability.slots_for_patient_day(
            db, doctor=doctor, patient_zone="Asia/Kolkata", patient_day=past, now=clock.now()
        )
        == []
    )


def test_load_doctor_missing_or_patient_is_none(db: Session) -> None:
    asha = make_patient(db)
    assert availability.load_doctor(db, asha.id) is None
    assert availability.load_doctor(db, 999_999) is None


@pytest.mark.parametrize("kind", ["booking", "time off"])
def test_a_slot_crossing_the_patients_midnight_sees_what_follows(db: Session, kind: str) -> None:
    """13:00 New York is 23:30 in Kolkata, so the hour runs into the patient's next day."""
    alex = make_doctor(db, email="alex@test.dev", zone="America/New_York", minutes=60)
    start = datetime(2027, 1, 12, 18, 30, tzinfo=UTC)  # 13:30 New York
    if kind == "booking":
        asha = make_patient(db)
        make_appointment(db, doctor=alex, patient=asha, start=start)
    else:
        end = start + timedelta(minutes=30)
        make_block(db, doctor=alex, start=start, end=end)
    db.commit()
    doctor = availability.load_doctor(db, alex.id)
    assert doctor is not None
    slots = availability.slots_for_patient_day(
        db,
        doctor=doctor,
        patient_zone="Asia/Kolkata",
        patient_day=date(2027, 1, 12),
        now=start - timedelta(days=2),
    )
    assert slots, "earlier times that day are open"
    assert all(s.end <= start for s in slots)
