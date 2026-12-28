import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import FixedClock
from app.db.models import User
from app.services import auth
from scripts import load_test
from tests.factories import make_doctor


def test_prepare_writes_working_sessions_and_cleanup_removes_them(
    db: Session, session_factory: sessionmaker[Session], clock: FixedClock, tmp_path: Path
) -> None:
    meera = make_doctor(db, email="meera@slotzero.demo")
    db.commit()
    out = tmp_path / "sessions.json"

    load_test.prepare(
        session_factory, doctor_email="MEERA@slotzero.demo", count=5, out=out, now=clock.now()
    )

    data = json.loads(out.read_text())
    assert data["doctor_id"] == meera.id
    assert len(data["sessions"]) == 5
    with session_factory() as check:
        user = auth.user_for_token(check, token=data["sessions"][0]["token"], now=clock.now())
        assert user is not None and user.role == "patient"
        assert user.csrf_token == data["sessions"][0]["csrf"]

    assert load_test.cleanup(session_factory) == 5
    with session_factory() as check:
        left = check.scalar(select(func.count()).where(User.email.like("loadtest-%")))
    assert left == 0


def test_summarize_counts_and_verdict() -> None:
    results = [(201, "", 40.0)] + [(409, "SLOT_TAKEN", 50.0 + i) for i in range(49)]
    summary = load_test.summarize(results)
    assert summary.verdict_ok
    assert summary.by_outcome == {"201 created": 1, "409 SLOT_TAKEN": 49}
    assert summary.p50_ms > 0 and summary.p95_ms >= summary.p50_ms
    assert not load_test.summarize([(201, "", 1.0), (201, "", 1.0)]).verdict_ok
