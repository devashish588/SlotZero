from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import FixedClock
from app.db.models import Appointment, Sandbox, User
from scripts import reset_demo
from tests.factories import make_appointment, make_doctor, make_patient

TUE_10 = datetime(2027, 1, 12, 10, 0, tzinfo=UTC)


def test_reset_restores_the_shared_demo_and_leaves_visitors_alone(
    db: Session, session_factory: sessionmaker[Session], clock: FixedClock
) -> None:
    visitor = Sandbox(token_hash="x" * 64, created_at=clock.now(), expires_at=TUE_10)
    db.add(visitor)
    db.flush()
    theirs = make_patient(db, email="visitor@test.dev", full_name="Visitor", sandbox_id=visitor.id)
    make_appointment(db, doctor=make_doctor(db), patient=make_patient(db), start=TUE_10)
    db.commit()

    reset_demo.reset_global(db, password="seed-password-1", now=clock.now())
    db.commit()

    assert db.scalar(select(func.count()).select_from(Appointment)) == 0
    emails = set(db.scalars(select(User.email).where(User.sandbox_id.is_(None))))
    assert len(emails) == 8 and all(e.endswith("@slotzero.demo") for e in emails)
    assert db.get(User, theirs.id) is not None


def test_reset_needs_an_explicit_yes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["reset_demo"])
    monkeypatch.setattr(reset_demo, "make_engine", lambda _: pytest.fail("touched the database"))
    with pytest.raises(SystemExit):
        reset_demo.main()
