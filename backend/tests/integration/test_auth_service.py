from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.core.errors import AppError
from app.services import auth


def register(db: Session, clock: FixedClock, email: str = "asha@test.dev") -> int:
    user = auth.register_patient(
        db,
        full_name="Asha Verma",
        email=email,
        password="password-123",
        timezone="Asia/Kolkata",
        now=clock.now(),
    )
    return user.id


def test_register_normalizes_email(db: Session, clock: FixedClock) -> None:
    auth.register_patient(
        db,
        full_name="Asha Verma",
        email="  Asha@Test.DEV ",
        password="password-123",
        timezone="Asia/Kolkata",
        now=clock.now(),
    )
    user = auth.authenticate(db, email="asha@test.dev", password="password-123")
    assert user is not None
    assert user.email == "asha@test.dev"
    assert user.role == "patient"


def test_register_duplicate_email_any_case_409(db: Session, clock: FixedClock) -> None:
    register(db, clock)
    with pytest.raises(AppError) as caught:
        register(db, clock, email="ASHA@test.dev")
    assert (caught.value.status, caught.value.code) == (409, "EMAIL_TAKEN")


def test_authenticate_with_spaces_and_case(db: Session, clock: FixedClock) -> None:
    register(db, clock)
    assert auth.authenticate(db, email=" ASHA@TEST.dev ", password="password-123") is not None
    assert auth.authenticate(db, email="asha@test.dev", password="wrong-password") is None
    assert auth.authenticate(db, email="nobody@test.dev", password="password-123") is None


def test_session_round_trip(db: Session, clock: FixedClock) -> None:
    user_id = register(db, clock)
    token, csrf = auth.create_session(db, user_id=user_id, now=clock.now(), days=7)
    current = auth.user_for_token(db, token=token, now=clock.now())
    assert current is not None
    assert (current.id, current.csrf_token, current.timezone) == (user_id, csrf, "Asia/Kolkata")
    assert current.sandbox_id is None


def test_session_expires_by_clock(db: Session, clock: FixedClock) -> None:
    user_id = register(db, clock)
    token, _ = auth.create_session(db, user_id=user_id, now=clock.now(), days=7)
    later = clock.now() + timedelta(days=7, seconds=1)
    assert auth.user_for_token(db, token=token, now=later) is None


def test_deleted_session_is_none(db: Session, clock: FixedClock) -> None:
    user_id = register(db, clock)
    token, _ = auth.create_session(db, user_id=user_id, now=clock.now(), days=7)
    auth.delete_session(db, token=token)
    assert auth.user_for_token(db, token=token, now=clock.now()) is None


def test_unknown_token_is_none(db: Session, clock: FixedClock) -> None:
    assert auth.user_for_token(db, token="not-a-real-token", now=clock.now()) is None


def test_set_timezone(db: Session, clock: FixedClock) -> None:
    user_id = register(db, clock)
    auth.set_timezone(db, user_id=user_id, zone="Europe/London")
    token, _ = auth.create_session(db, user_id=user_id, now=clock.now(), days=7)
    current = auth.user_for_token(db, token=token, now=clock.now())
    assert current is not None and current.timezone == "Europe/London"


def test_set_timezone_rejects_other_zones(db: Session, clock: FixedClock) -> None:
    user_id = register(db, clock)
    with pytest.raises(AppError) as caught:
        auth.set_timezone(db, user_id=user_id, zone="Asia/Calcutta")
    assert caught.value.status == 422
