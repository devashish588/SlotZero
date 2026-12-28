from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from tests.factories import make_doctor

SLOT = "2027-01-12T10:00:00Z"  # Tue, 10:00 London
LATER = "2027-01-12T11:00:00Z"


@pytest.fixture
def meera(db: Session) -> int:
    doctor = make_doctor(db, password="password-123")
    db.commit()
    return doctor.id


def register(client: TestClient, email: str, zone: str, name: str) -> str:
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "email": email, "password": "password-123", "timezone": zone},
    )
    assert response.status_code == 201, response.text
    return str(response.json()["csrf_token"])


def login(client: TestClient, email: str) -> str:
    client.cookies.clear()
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "password-123"})
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


def book(client: TestClient, csrf: str, doctor_id: int, start: str, key: str = "k1"):  # type: ignore[no-untyped-def]
    return client.post(
        "/api/v1/appointments",
        json={"doctor_id": doctor_id, "start_at": start, "idempotency_key": key},
        headers={"X-CSRF-Token": csrf},
    )


def test_asha_books_meera_and_both_see_the_same_instant(client: TestClient, meera: int) -> None:
    csrf = register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    created = book(client, csrf, meera, SLOT)
    assert created.status_code == 201, created.text
    appt = created.json()
    assert appt["start_at"] == SLOT and appt["end_at"] == "2027-01-12T10:30:00Z"
    assert appt["doctor"]["timezone"] == "Europe/London"
    assert appt["can_change"] is True

    replay = book(client, csrf, meera, SLOT)
    assert replay.status_code == 200 and replay.json()["id"] == appt["id"]

    mine = client.get("/api/v1/appointments", params={"when": "upcoming"}).json()
    assert [a["id"] for a in mine] == [appt["id"]]

    login(client, "meera@test.dev")
    theirs = client.get("/api/v1/appointments", params={"when": "upcoming"}).json()
    assert [
        (a["start_at"], a["patient"]["full_name"], a["patient"]["timezone"]) for a in theirs
    ] == [(SLOT, "Asha Verma", "Asia/Kolkata")]


def test_other_patient_gets_404_and_no_data(client: TestClient, meera: int) -> None:
    csrf = register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    appt_id = book(client, csrf, meera, SLOT).json()["id"]
    sam = register(client, "sam@test.dev", "America/New_York", "Sam Taylor")
    headers = {"X-CSRF-Token": sam}
    for response in (
        client.get(f"/api/v1/appointments/{appt_id}"),
        client.get(f"/api/v1/appointments/{appt_id}/history"),
        client.post(f"/api/v1/appointments/{appt_id}/cancel", headers=headers),
        client.post(
            f"/api/v1/appointments/{appt_id}/reschedule", json={"start_at": LATER}, headers=headers
        ),
    ):
        assert response.status_code == 404
        assert "Asha" not in response.text


def test_second_patient_is_told_the_slot_is_taken(client: TestClient, meera: int) -> None:
    asha = register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    assert book(client, asha, meera, SLOT).status_code == 201
    sam = register(client, "sam@test.dev", "America/New_York", "Sam Taylor")
    response = book(client, sam, meera, SLOT, key="sam-1")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SLOT_TAKEN"


def test_doctor_cannot_book_and_csrf_is_required(client: TestClient, meera: int) -> None:
    doc = login(client, "meera@test.dev")
    assert book(client, doc, meera, SLOT).status_code == 403
    register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    missing = client.post(
        "/api/v1/appointments",
        json={"doctor_id": meera, "start_at": SLOT, "idempotency_key": "x"},
    )
    assert missing.status_code == 403


def test_naive_start_is_422(client: TestClient, meera: int) -> None:
    csrf = register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    response = book(client, csrf, meera, "2027-01-18T10:00:00")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_cancel_reschedule_history_and_past_list(
    client: TestClient, meera: int, clock: FixedClock
) -> None:
    csrf = register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    headers = {"X-CSRF-Token": csrf}
    appt_id = book(client, csrf, meera, SLOT).json()["id"]

    moved = client.post(
        f"/api/v1/appointments/{appt_id}/reschedule", json={"start_at": LATER}, headers=headers
    )
    assert moved.status_code == 200 and moved.json()["start_at"] == LATER
    same = client.post(
        f"/api/v1/appointments/{appt_id}/reschedule", json={"start_at": LATER}, headers=headers
    )
    assert same.status_code == 409 and same.json()["error"]["code"] == "SAME_TIME"

    clock.set(clock.now().replace(month=1, day=12, hour=9, minute=1))  # < 2 h before 11:00
    late = client.post(f"/api/v1/appointments/{appt_id}/cancel", headers=headers)
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "CANCEL_WINDOW_CLOSED"
    assert client.get(f"/api/v1/appointments/{appt_id}").json()["can_change"] is False

    clock.advance(-timedelta(hours=4))
    done = client.post(f"/api/v1/appointments/{appt_id}/cancel", headers=headers)
    assert done.status_code == 200 and done.json()["status"] == "cancelled"

    history = client.get(f"/api/v1/appointments/{appt_id}/history").json()
    assert [(e["action"], e["actor_name"], e["actor_role"]) for e in history] == [
        ("booked", "Asha Verma", "patient"),
        ("rescheduled", "Asha Verma", "patient"),
        ("cancelled", "Asha Verma", "patient"),
    ]
    assert history[1]["old_start_at"] == SLOT and history[1]["new_start_at"] == LATER

    assert client.get("/api/v1/appointments", params={"when": "upcoming"}).json() == []
    past = client.get("/api/v1/appointments", params={"when": "past"}).json()
    assert [a["status"] for a in past] == ["cancelled"]


# --- from the slice 2-3 review --------------------------------------------------------


@pytest.mark.parametrize("start", ["9999-12-31T23:59:59Z", "0001-01-01T00:00:00+05:30"])
def test_extreme_booking_times_are_422(client: TestClient, meera: int, start: str) -> None:
    csrf = register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    assert book(client, csrf, meera, start).status_code == 422
    assert book(client, csrf, 10**20, SLOT).status_code == 422
    for path in ("/doctors?available_on=0001-01-01", f"/doctors/{meera}/slots?date=0001-01-01"):
        assert client.get(f"/api/v1{path}").status_code == 422


def test_patient_cannot_hold_two_overlapping_appointments(
    client: TestClient, meera: int, db: Session
) -> None:
    alex = make_doctor(db, email="alex@test.dev", full_name="Dr. Alex Morgan").id
    db.commit()
    csrf = register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    assert book(client, csrf, meera, SLOT).status_code == 201
    clash = book(client, csrf, alex, SLOT, key="k2")
    assert clash.status_code == 409 and clash.json()["error"]["code"] == "PATIENT_BUSY"
    assert "Dr. Meera Sharma" in clash.json()["error"]["message"]
    later = book(client, csrf, alex, LATER, key="k3")
    assert later.status_code == 201
    move = client.post(
        f"/api/v1/appointments/{later.json()['id']}/reschedule",
        json={"start_at": SLOT},
        headers={"X-CSRF-Token": csrf},
    )
    assert move.status_code == 409 and move.json()["error"]["code"] == "PATIENT_BUSY"


def test_replaying_a_cancelled_booking_is_not_a_confirmation(
    client: TestClient, meera: int
) -> None:
    csrf = register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    appt_id = book(client, csrf, meera, SLOT).json()["id"]
    client.post(f"/api/v1/appointments/{appt_id}/cancel", headers={"X-CSRF-Token": csrf})
    replay = book(client, csrf, meera, SLOT)
    assert replay.status_code == 409
    assert replay.json()["error"]["code"] == "BOOKING_CANCELLED"


def test_search_treats_wildcards_as_text(client: TestClient, meera: int) -> None:
    register(client, "asha@test.dev", "Asia/Kolkata", "Asha Verma")
    for text in ("%", "_", "\\"):
        assert client.get("/api/v1/doctors", params={"name": text}).json() == []
