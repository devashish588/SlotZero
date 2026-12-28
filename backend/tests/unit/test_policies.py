from datetime import UTC, datetime, timedelta

from app.domain.policies import PATIENT_CHANGE_CUTOFF, patient_can_change

START = datetime(2027, 1, 11, 10, 0, tzinfo=UTC)


def test_cutoff_is_two_hours() -> None:
    assert PATIENT_CHANGE_CUTOFF == timedelta(hours=2)


def test_exactly_two_hours_before_is_allowed() -> None:
    assert patient_can_change(START, START - timedelta(hours=2))


def test_one_fifty_nine_before_is_not() -> None:
    assert not patient_can_change(START, START - timedelta(hours=1, minutes=59))


def test_past_appointment_is_not() -> None:
    assert not patient_can_change(START, START + timedelta(minutes=1))
