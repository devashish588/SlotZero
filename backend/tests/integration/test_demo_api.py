from collections import Counter
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import FixedClock
from app.db.engine import lock_doctor, unit_of_work
from app.db.models import Appointment, Sandbox, User
from tests.conftest import signup
from tests.factories import make_doctor


def enter(client: TestClient, persona: str) -> dict:  # type: ignore[type-arg]
    response = client.post("/api/v1/demo/sessions", json={"persona": persona})
    assert response.status_code == 200, response.text
    return dict(response.json())


def new_visitor(client: TestClient) -> None:
    client.cookies.clear()


def doctors(client: TestClient) -> dict[str, int]:
    return {d["full_name"]: d["id"] for d in client.get("/api/v1/doctors").json()}


def book(client: TestClient, csrf: str, doctor_id: int) -> int:
    body = {"doctor_id": doctor_id, "start_at": "2027-01-12T10:00:00Z", "idempotency_key": "d"}
    response = client.post("/api/v1/appointments", json=body, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def count(db: Session, model: type) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def test_one_click_enters_a_ready_demo(client: TestClient) -> None:
    me = enter(client, "asha")
    assert me["user"]["full_name"] == "Asha Verma" and me["user"]["is_demo"] is True
    assert me["user"]["timezone"] == "Asia/Kolkata"
    found = client.get("/api/v1/doctors").json()
    assert len(found) == 6 and all(d["next_available"] for d in found)


def test_switching_person_keeps_the_same_private_world(client: TestClient, db: Session) -> None:
    csrf = enter(client, "asha")["csrf_token"]
    appt_id = book(client, csrf, doctors(client)["Dr. Meera Sharma"])
    enter(client, "meera")
    assert [a["id"] for a in client.get("/api/v1/appointments").json()] == [appt_id]
    assert count(db, Sandbox) == 1


def test_visitors_are_isolated(client: TestClient) -> None:
    csrf = enter(client, "asha")["csrf_token"]
    meera = doctors(client)["Dr. Meera Sharma"]
    appt_id = book(client, csrf, meera)
    new_visitor(client)
    enter(client, "asha")
    assert doctors(client)["Dr. Meera Sharma"] != meera
    assert client.get(f"/api/v1/doctors/{meera}").status_code == 404
    assert client.get(f"/api/v1/appointments/{appt_id}").status_code == 404


@pytest.mark.parametrize("how", ["forged", "expired"])
def test_bad_sandbox_cookie_starts_fresh(
    client: TestClient, db: Session, clock: FixedClock, how: str
) -> None:
    enter(client, "asha")
    if how == "forged":
        client.cookies.clear()
        client.cookies.set("slotzero_sandbox", "made-up")
    else:
        clock.advance(timedelta(hours=24, seconds=1))
    enter(client, "asha")
    # The forged one leaves the first alone; the expired one is cleaned up.
    assert count(db, Sandbox) == (2 if how == "forged" else 1)


def test_cleanup_removes_only_expired_sandboxes(
    client: TestClient, db: Session, clock: FixedClock
) -> None:
    make_doctor(db, email="global@test.dev")
    db.commit()
    csrf = enter(client, "asha")["csrf_token"]
    book(client, csrf, doctors(client)["Dr. Meera Sharma"])
    clock.advance(timedelta(hours=25))
    new_visitor(client)
    enter(client, "sam")
    assert count(db, Sandbox) == 1 and count(db, Appointment) == 0
    assert count(db, User) == 8 + 1


def test_sandbox_people_have_no_password(client: TestClient) -> None:
    email = enter(client, "asha")["user"]["email"]
    new_visitor(client)
    for password in ("!", "demo-password-1"):
        body = {"email": email, "password": password}
        assert client.post("/api/v1/auth/login", json=body).status_code == 401


def test_unknown_persona_is_422(client: TestClient) -> None:
    assert client.post("/api/v1/demo/sessions", json={"persona": "bob"}).status_code == 422


def test_sandbox_creation_is_limited_but_switching_is_not(client: TestClient) -> None:
    for _ in range(10):
        new_visitor(client)
        enter(client, "asha")
    for _ in range(3):
        enter(client, "meera")
    new_visitor(client)
    refused = client.post("/api/v1/demo/sessions", json={"persona": "asha"})
    assert refused.status_code == 429


# --- race -----------------------------------------------------------------------------


def race(client: TestClient, csrf: str, doctor_id: int):  # type: ignore[no-untyped-def]
    body = {"doctor_id": doctor_id}
    return client.post("/api/v1/demo/race", json=body, headers={"X-CSRF-Token": csrf})


def test_race_has_exactly_one_winner_and_it_is_real(client: TestClient) -> None:
    csrf = enter(client, "asha")["csrf_token"]
    meera = doctors(client)["Dr. Meera Sharma"]
    for _ in range(2):  # a second race takes the next slot, with the same result
        body = race(client, csrf, meera).json()
        assert Counter(a["outcome"] for a in body["attempts"]) == {"confirmed": 1, "SLOT_TAKEN": 19}
        assert (body["confirmed"], body["refused"]) == (1, 19)
        assert all(a["ms"] >= 0 for a in body["attempts"])
    enter(client, "meera")
    booked = client.get("/api/v1/appointments").json()
    assert len(booked) == 2 and booked[-1]["start_at"] == body["start_at"]
    assert booked[-1]["patient"]["full_name"].startswith("Race bot")


def test_race_is_for_sandboxes_only(client: TestClient, db: Session) -> None:
    doctor = make_doctor(db, email="global@test.dev")
    db.commit()
    csrf = signup(client)
    assert race(client, csrf, doctor.id).status_code == 403
    new_visitor(client)
    csrf = enter(client, "asha")["csrf_token"]
    assert race(client, csrf, doctor.id).status_code == 404
    assert race(client, "wrong", doctor.id).status_code == 403


def test_race_with_no_open_time_says_so(client: TestClient) -> None:
    csrf = enter(client, "meera")["csrf_token"]
    body = {"timezone": "Europe/London", "consultation_minutes": 30, "hours": []}
    headers = {"X-CSRF-Token": csrf}
    assert client.put("/api/v1/doctor/settings", json=body, headers=headers).status_code == 200
    csrf = enter(client, "asha")["csrf_token"]
    response = race(client, csrf, doctors(client)["Dr. Meera Sharma"])
    assert response.status_code == 409 and response.json()["error"]["code"] == "NO_OPEN_SLOT"


def test_race_is_limited_per_sandbox(client: TestClient) -> None:
    csrf = enter(client, "asha")["csrf_token"]
    meera = doctors(client)["Dr. Meera Sharma"]
    assert [race(client, csrf, meera).status_code for _ in range(6)] == [200] * 5 + [429]


def test_a_race_bot_that_times_out_is_a_refusal_not_a_crash(
    client: TestClient, session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    csrf = client.post("/api/v1/demo/sessions", json={"persona": "asha"}).json()["csrf_token"]
    doctor_id = client.get("/api/v1/doctors").json()[0]["id"]
    monkeypatch.setattr("app.db.engine.LOCK_TIMEOUT_MS", 200)
    with unit_of_work(session_factory) as holder:
        lock_doctor(holder, doctor_id)
        body = {"doctor_id": doctor_id}
        response = client.post("/api/v1/demo/race", json=body, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200, response.text
    assert {a["outcome"] for a in response.json()["attempts"]} == {"BUSY"}


def test_a_failed_cleanup_does_not_stop_a_new_visitor(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object, **__: object) -> None:
        raise OperationalError("delete", {}, Exception("too slow"))

    monkeypatch.setattr("app.services.sandbox.clean_up", broken)
    assert client.post("/api/v1/demo/sessions", json={"persona": "asha"}).status_code == 200
