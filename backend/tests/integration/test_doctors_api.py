from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import Sandbox, User
from tests.conftest import signup
from tests.factories import CREATED, make_appointment, make_doctor, make_patient


def seed_doctors(db: Session) -> dict[str, int]:
    meera = make_doctor(db)
    alex = make_doctor(
        db,
        email="alex@test.dev",
        zone="America/New_York",
        full_name="Dr. Alex Morgan",
        specialization="Family Medicine",
    )
    idle = make_doctor(db, email="idle@test.dev", full_name="Dr. Idle Ivy", hours={})
    db.commit()
    return {"meera": meera.id, "alex": alex.id, "idle": idle.id}


def test_search_lists_doctors_sorted(client: TestClient, db: Session) -> None:
    seed_doctors(db)
    signup(client)
    names = [d["full_name"] for d in client.get("/api/v1/doctors").json()]
    assert names == ["Dr. Alex Morgan", "Dr. Idle Ivy", "Dr. Meera Sharma"]


def test_name_and_specialization_filters(client: TestClient, db: Session) -> None:
    seed_doctors(db)
    signup(client)
    by_name = client.get("/api/v1/doctors", params={"name": "MEERA"}).json()
    assert [d["full_name"] for d in by_name] == ["Dr. Meera Sharma"]
    by_spec = client.get("/api/v1/doctors", params={"specialization": "family"}).json()
    assert [d["full_name"] for d in by_spec] == ["Dr. Alex Morgan"]


def test_available_on_drops_doctors_without_slots(client: TestClient, db: Session) -> None:
    ids = seed_doctors(db)
    signup(client)
    listed = client.get("/api/v1/doctors", params={"available_on": "2027-01-12"}).json()
    assert ids["idle"] not in {d["id"] for d in listed}
    meera = next(d for d in listed if d["id"] == ids["meera"])
    assert meera["available_count"] > 0


def test_next_available_present_or_null(client: TestClient, db: Session) -> None:
    ids = seed_doctors(db)
    signup(client)
    by_id = {d["id"]: d for d in client.get("/api/v1/doctors").json()}
    assert by_id[ids["meera"]]["next_available"].endswith("Z")
    assert by_id[ids["idle"]]["next_available"] is None


def test_doctor_role_is_forbidden(client: TestClient, db: Session) -> None:
    make_doctor(db, email="doc@test.dev", password="password-123")
    db.commit()
    client.post("/api/v1/auth/login", json={"email": "doc@test.dev", "password": "password-123"})
    assert client.get("/api/v1/doctors").status_code == 403


def test_other_sandbox_doctor_is_invisible(client: TestClient, db: Session) -> None:
    seed_doctors(db)
    sandbox = Sandbox(token_hash="x", created_at=CREATED, expires_at=CREATED + timedelta(days=1))
    db.add(sandbox)
    db.flush()
    hidden = make_doctor(db, email="hidden@test.dev", full_name="Dr. Hidden", sandbox_id=sandbox.id)
    db.commit()
    signup(client)
    assert hidden.id not in {d["id"] for d in client.get("/api/v1/doctors").json()}
    assert client.get(f"/api/v1/doctors/{hidden.id}").status_code == 404
    slots = client.get(f"/api/v1/doctors/{hidden.id}/slots", params={"date": "2027-01-12"})
    assert slots.status_code == 404


def test_detail_and_slots(client: TestClient, db: Session) -> None:
    ids = seed_doctors(db)
    signup(client)
    detail = client.get(f"/api/v1/doctors/{ids['meera']}").json()
    assert detail["timezone"] == "Europe/London"
    body = client.get(f"/api/v1/doctors/{ids['meera']}/slots", params={"date": "2027-01-12"}).json()
    assert body["doctor_timezone"] == "Europe/London"
    assert body["slots"][0]["start_at"] == "2027-01-12T09:00:00Z"


def test_weekend_has_no_slots(client: TestClient, db: Session) -> None:
    ids = seed_doctors(db)
    signup(client)
    body = client.get(f"/api/v1/doctors/{ids['meera']}/slots", params={"date": "2027-01-16"}).json()
    assert body["slots"] == []


def test_past_date_is_empty_not_error(client: TestClient, db: Session) -> None:
    ids = seed_doctors(db)
    signup(client)
    past = client.get(f"/api/v1/doctors/{ids['meera']}/slots", params={"date": "2027-01-04"})
    assert past.status_code == 200 and past.json()["slots"] == []


def test_invalid_date_is_422(client: TestClient, db: Session) -> None:
    ids = seed_doctors(db)
    signup(client)
    bad = client.get(f"/api/v1/doctors/{ids['meera']}/slots", params={"date": "2027-02-30"})
    assert bad.status_code == 422


def test_horizon_is_90_days(client: TestClient, db: Session) -> None:
    ids = seed_doctors(db)
    signup(client)  # Asha: today in Kolkata is 2027-01-11
    ok = client.get(f"/api/v1/doctors/{ids['meera']}/slots", params={"date": "2027-04-11"})
    far = client.get(f"/api/v1/doctors/{ids['meera']}/slots", params={"date": "2027-04-12"})
    assert ok.status_code == 200
    assert far.status_code == 422
    assert far.json()["error"]["message"] == "You can book up to 90 days ahead."


def test_exclude_of_someone_elses_appointment_is_ignored(client: TestClient, db: Session) -> None:
    ids = seed_doctors(db)
    sam = make_patient(db, email="sam@test.dev", zone="America/New_York", full_name="Sam")
    meera_user = db.get(User, ids["meera"])
    assert meera_user is not None
    sams = make_appointment(
        db, doctor=meera_user, patient=sam, start=datetime(2027, 1, 12, 10, tzinfo=UTC)
    )
    db.commit()
    signup(client)
    body = client.get(
        f"/api/v1/doctors/{ids['meera']}/slots",
        params={"date": "2027-01-12", "exclude_appointment_id": sams.id},
    ).json()
    assert "2027-01-12T10:00:00Z" not in {s["start_at"] for s in body["slots"]}
