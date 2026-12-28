from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.db.models import Doctor, User, WeeklyHour
from app.db.queries import hours_for
from app.demo.personas import PERSONAS
from app.domain.scheduling import validate_weekly_hours
from app.services import auth
from scripts.seed import seed_global


def test_personas_cover_the_brief_cast() -> None:
    keys = {p.key for p in PERSONAS}
    assert {"meera", "alex", "asha", "sam"} <= keys
    meera = next(p for p in PERSONAS if p.key == "meera")
    assert (meera.role, meera.timezone, meera.minutes) == ("doctor", "Europe/London", 30)
    asha = next(p for p in PERSONAS if p.key == "asha")
    assert (asha.role, asha.timezone) == ("patient", "Asia/Kolkata")


def test_seed_creates_personas_with_valid_hours(db: Session, clock: FixedClock) -> None:
    created = seed_global(db, password="seed-password-1", now=clock.now())
    assert created == 8
    assert db.scalar(select(func.count()).select_from(Doctor)) == 6
    for doctor_id in db.scalars(select(Doctor.user_id)):
        rows = db.scalars(select(WeeklyHour).where(WeeklyHour.doctor_id == doctor_id)).all()
        assert rows, "every seeded doctor has editable default hours"
        validate_weekly_hours(hours_for(rows))


def test_seed_is_idempotent(db: Session, clock: FixedClock) -> None:
    seed_global(db, password="seed-password-1", now=clock.now())
    assert seed_global(db, password="seed-password-1", now=clock.now()) == 0


def test_seeded_emails_are_lowercase_and_can_sign_in(db: Session, clock: FixedClock) -> None:
    seed_global(db, password="seed-password-1", now=clock.now())
    emails = db.scalars(select(User.email)).all()
    assert all(e == e.lower() and e.endswith("@slotzero.demo") for e in emails)
    assert auth.authenticate(db, email="asha@slotzero.demo", password="seed-password-1")
