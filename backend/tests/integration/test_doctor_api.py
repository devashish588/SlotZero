from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.db.models import User
from tests.conftest import signup
from tests.factories import make_appointment, make_doctor, make_patient

TUE_10 = datetime(2027, 1, 12, 10, 0, tzinfo=UTC)
WEEK = [
    {"weekday": d, "start": s, "end": e}
    for d in range(5)
    for s, e in (("09:00", "12:00"), ("13:00", "17:00"))
]


class Doc:
    """Dr. Meera signed in, with Asha and a second doctor in the database."""

    def __init__(self, client: TestClient, db: Session) -> None:
        self.client, self.db = client, db
        self.meera = make_doctor(db, password="password-123")
        self.alex = make_doctor(db, email="alex@test.dev", full_name="Dr. Alex Morgan")
        self.asha = make_patient(db, password="password-123")
        db.commit()
        self.csrf = self.login("meera@test.dev")

    def login(self, email: str) -> str:
        self.client.cookies.clear()
        body = {"email": email, "password": "password-123"}
        response = self.client.post("/api/v1/auth/login", json=body)
        assert response.status_code == 200, response.text
        self.csrf = str(response.json()["csrf_token"])
        return self.csrf

    def book(self, start: datetime = TUE_10, doctor: User | None = None) -> int:
        appt = make_appointment(
            self.db, doctor=doctor or self.meera, patient=self.asha, start=start
        )
        self.db.commit()
        return appt.id

    def send(self, method: str, path: str, body: object = None):  # type: ignore[no-untyped-def]
        return self.client.request(
            method, f"/api/v1{path}", json=body, headers={"X-CSRF-Token": self.csrf}
        )

    def save(self, hours: list[dict[str, object]], zone: str = "Europe/London", minutes: int = 30):  # type: ignore[no-untyped-def]
        body = {"timezone": zone, "consultation_minutes": minutes, "hours": hours}
        return self.send("PUT", "/doctor/settings", body)

    def block(self, start: str, end: str, label: str = "Leave"):  # type: ignore[no-untyped-def]
        body = {"start_local": start, "end_local": end, "label": label}
        return self.send("POST", "/doctor/blocks", body)

    def patient_slots(self, day: str) -> list[str]:
        self.login("asha@test.dev")
        body = self.client.get(
            f"/api/v1/doctors/{self.meera.id}/slots", params={"date": day}
        ).json()
        self.login("meera@test.dev")
        return [s["start_at"] for s in body["slots"]]


@pytest.fixture
def doc(client: TestClient, db: Session) -> Doc:
    return Doc(client, db)


def error(response) -> dict:  # type: ignore[no-untyped-def,type-arg]
    return dict(response.json()["error"])


# --- settings -------------------------------------------------------------------------


def test_settings_round_trip_changes_patient_slots(doc: Doc) -> None:
    saved = doc.save([{"weekday": 1, "start": "14:00", "end": "16:00"}], minutes=60)
    assert saved.status_code == 200, saved.text
    assert doc.send("GET", "/doctor/settings").json() == {
        "timezone": "Europe/London",
        "consultation_minutes": 60,
        "hours": [{"weekday": 1, "start": "14:00", "end": "16:00"}],
    }
    assert doc.patient_slots("2027-01-12") == ["2027-01-12T14:00:00Z", "2027-01-12T15:00:00Z"]


@pytest.mark.parametrize(
    "hours",
    [
        [
            {"weekday": 0, "start": "09:00", "end": "12:00"},
            {"weekday": 0, "start": "11:00", "end": "13:00"},
        ],
        [{"weekday": 0, "start": "12:00", "end": "09:00"}],
        [{"weekday": 7, "start": "09:00", "end": "12:00"}],
        [{"weekday": 0, "start": "9am", "end": "12:00"}],
        [{"weekday": 0, "start": "09:00", "end": "24:00"}],
    ],
)
def test_invalid_hours_are_422(doc: Doc, hours: list[dict[str, object]]) -> None:
    assert doc.save(hours).status_code == 422
    assert len(doc.send("GET", "/doctor/settings").json()["hours"]) == 10


def test_hours_that_drop_a_booking_are_refused_and_list_it(doc: Doc) -> None:
    appt_id = doc.book()
    response = doc.save([{"weekday": 0, "start": "09:00", "end": "17:00"}])
    assert response.status_code == 409
    assert error(response)["code"] == "SCHEDULE_CONFLICT"
    assert error(response)["conflicts"] == [
        {
            "id": appt_id,
            "patient_name": "Asha Verma",
            "start_at": "2027-01-12T10:00:00Z",
            "end_at": "2027-01-12T10:30:00Z",
        }
    ]
    assert len(doc.send("GET", "/doctor/settings").json()["hours"]) == 10


def test_changing_only_the_zone_is_checked_too(doc: Doc) -> None:
    doc.book()  # 10:00 London is 05:00 in New York, outside 09:00-17:00
    response = doc.save(WEEK, zone="America/New_York")
    assert response.status_code == 409 and error(response)["code"] == "SCHEDULE_CONFLICT"


def test_profile_endpoint_cannot_bypass_the_zone_check(doc: Doc) -> None:
    doc.book()
    response = doc.send("PATCH", "/me", {"timezone": "America/New_York"})
    assert response.status_code == 409 and error(response)["code"] == "USE_DOCTOR_SETTINGS"
    assert doc.client.get("/api/v1/auth/me").json()["user"]["timezone"] == "Europe/London"


def test_past_bookings_do_not_block_changes(doc: Doc, clock: FixedClock) -> None:
    doc.book()
    clock.set(TUE_10 + timedelta(minutes=30))
    assert doc.save([{"weekday": 0, "start": "09:00", "end": "17:00"}]).status_code == 200


# --- blocks ---------------------------------------------------------------------------


def test_block_removes_slots_and_deleting_restores_them(doc: Doc) -> None:
    created = doc.block("2027-01-12T09:00", "2027-01-12T12:00", "  Training ")
    assert created.status_code == 201, created.text
    assert created.json()["label"] == "Training"
    assert doc.patient_slots("2027-01-12")[0] == "2027-01-12T13:00:00Z"
    assert [b["id"] for b in doc.send("GET", "/doctor/blocks").json()] == [created.json()["id"]]
    assert doc.send("DELETE", f"/doctor/blocks/{created.json()['id']}").status_code == 204
    assert doc.patient_slots("2027-01-12")[0] == "2027-01-12T09:00:00Z"


def test_block_over_a_booking_is_refused_and_lists_it(doc: Doc) -> None:
    appt_id = doc.book()
    response = doc.block("2027-01-12T10:15", "2027-01-12T11:00")
    assert response.status_code == 409 and error(response)["code"] == "BLOCK_CONFLICT"
    assert [c["id"] for c in error(response)["conflicts"]] == [appt_id]
    assert doc.send("GET", "/doctor/blocks").json() == []


def test_block_touching_a_booking_is_allowed(doc: Doc) -> None:
    doc.book()
    assert doc.block("2027-01-12T09:00", "2027-01-12T10:00").status_code == 201
    assert doc.block("2027-01-12T10:30", "2027-01-12T11:00").status_code == 201


@pytest.mark.parametrize(
    ("start", "end", "code", "words"),
    [
        ("2027-03-28T01:30", "2027-03-28T04:00", "INVALID_LOCAL_TIME", "doesn't exist"),
        ("2027-10-31T00:00", "2027-10-31T01:30", "INVALID_LOCAL_TIME", "happens twice"),
        ("2027-01-12T11:00", "2027-01-12T10:00", "INVALID_BLOCK", "after it starts"),
        ("2027-01-04T09:00", "2027-01-04T10:00", "INVALID_BLOCK", "past"),
    ],
)
def test_bad_blocks_are_422(doc: Doc, start: str, end: str, code: str, words: str) -> None:
    response = doc.block(start, end)
    assert response.status_code == 422
    assert error(response)["code"] == code and words in error(response)["message"]


def test_block_with_a_zone_offset_is_422(doc: Doc) -> None:
    assert doc.block("2027-01-12T09:00Z", "2027-01-12T10:00Z").status_code == 422


def test_cannot_delete_another_doctors_block(doc: Doc) -> None:
    block_id = doc.block("2027-01-12T09:00", "2027-01-12T10:00").json()["id"]
    other = make_doctor(doc.db, email="eve@test.dev", password="password-123")
    doc.db.commit()
    doc.login(other.email)
    assert doc.send("DELETE", f"/doctor/blocks/{block_id}").status_code == 404


# --- calendar -------------------------------------------------------------------------


def test_calendar_shows_only_my_week(doc: Doc) -> None:
    mine = doc.book()
    doc.book(TUE_10, doctor=doc.alex)
    doc.book(TUE_10 + timedelta(days=7))
    doc.block("2027-01-13T09:00", "2027-01-13T10:00")
    params = {"from": "2027-01-11", "to": "2027-01-17"}
    body = doc.client.get("/api/v1/doctor/calendar", params=params).json()
    assert [a["id"] for a in body["appointments"]] == [mine]
    assert body["timezone"] == "Europe/London"
    assert len(body["blocks"]) == 1 and len(body["hours"]) == 10


@pytest.mark.parametrize("to", ["2027-01-10", "2027-03-11"])
def test_calendar_range_is_limited(doc: Doc, to: str) -> None:
    params = {"from": "2027-01-11", "to": to}
    assert doc.client.get("/api/v1/doctor/calendar", params=params).status_code == 422


def test_patients_are_refused(client: TestClient) -> None:
    signup(client)
    for path in ("settings", "blocks", "calendar?from=2027-01-11&to=2027-01-12"):
        assert client.get(f"/api/v1/doctor/{path}").status_code == 403


# --- cancel and reschedule ------------------------------------------------------------


def test_doctor_cancels_late_and_the_patient_sees_why(doc: Doc, clock: FixedClock) -> None:
    appt_id = doc.book()
    clock.set(TUE_10 - timedelta(minutes=30))  # inside the patients' 2-hour window
    path = f"/doctor/appointments/{appt_id}/cancel"
    response = doc.send("POST", path, {"reason": " Emergency surgery "})
    assert response.status_code == 200, response.text
    doc.login("asha@test.dev")
    seen = doc.client.get(f"/api/v1/appointments/{appt_id}").json()
    assert (seen["status"], seen["cancel_reason"]) == ("cancelled", "Emergency surgery")
    last = doc.client.get(f"/api/v1/appointments/{appt_id}/history").json()[-1]
    assert (last["actor_name"], last["actor_role"]) == ("Dr. Meera Sharma", "doctor")
    assert last["reason"] == "Emergency surgery"


@pytest.mark.parametrize("reason", ["", "  a  ", "x" * 301])
def test_doctor_reason_is_required(doc: Doc, reason: str) -> None:
    path = f"/doctor/appointments/{doc.book()}/cancel"
    assert doc.send("POST", path, {"reason": reason}).status_code == 422


def test_doctor_cannot_touch_another_doctors_appointment(doc: Doc) -> None:
    theirs = doc.book(doctor=doc.alex)
    base = f"/doctor/appointments/{theirs}"
    assert doc.send("POST", f"{base}/cancel", {"reason": "nope"}).status_code == 404
    move = {"start_at": "2027-01-12T14:00:00Z", "reason": "nope"}
    assert doc.send("POST", f"{base}/reschedule", move).status_code == 404
    assert doc.send("GET", f"{base}/slots?date=2027-01-12").status_code == 404


def test_doctor_cannot_change_a_started_appointment(doc: Doc, clock: FixedClock) -> None:
    appt_id = doc.book()
    clock.set(TUE_10)
    response = doc.send("POST", f"/doctor/appointments/{appt_id}/cancel", {"reason": "too late"})
    assert response.status_code == 409 and error(response)["code"] == "ALREADY_STARTED"


def test_doctor_moves_a_booking_to_an_open_slot(doc: Doc) -> None:
    appt_id = doc.book()
    base = f"/doctor/appointments/{appt_id}"
    slots = doc.send("GET", f"{base}/slots?date=2027-01-12").json()["slots"]
    assert "2027-01-12T14:00:00Z" in {s["start_at"] for s in slots}
    moved = doc.send(
        "POST", f"{base}/reschedule", {"start_at": "2027-01-12T14:00:00Z", "reason": "Clinic moved"}
    )
    assert moved.status_code == 200 and moved.json()["start_at"] == "2027-01-12T14:00:00Z"


def test_doctor_move_onto_a_taken_slot_keeps_the_original(doc: Doc) -> None:
    appt_id = doc.book()
    sam = make_patient(doc.db, email="sam@test.dev", full_name="Sam Taylor")
    make_appointment(doc.db, doctor=doc.meera, patient=sam, start=TUE_10 + timedelta(hours=1))
    doc.db.commit()
    response = doc.send(
        "POST",
        f"/doctor/appointments/{appt_id}/reschedule",
        {"start_at": "2027-01-12T11:00:00Z", "reason": "Clinic moved"},
    )
    assert response.status_code == 409 and error(response)["code"] == "SLOT_TAKEN"
    original = doc.send("GET", f"/appointments/{appt_id}").json()
    assert (original["start_at"], original["status"]) == ("2027-01-12T10:00:00Z", "confirmed")


# --- from the slice 2-3 review --------------------------------------------------------


def test_moving_keeps_the_booked_length(doc: Doc) -> None:
    appt_id = doc.book()  # 30 minutes
    assert doc.save(WEEK, minutes=15).status_code == 200
    base = f"/doctor/appointments/{appt_id}"
    slots = doc.send("GET", f"{base}/slots?date=2027-01-12").json()["slots"]
    assert "2027-01-12T14:15:00Z" not in {s["start_at"] for s in slots}  # a 30-minute grid
    move = {"start_at": "2027-01-12T14:00:00Z", "reason": "Clinic moved"}
    moved = doc.send("POST", f"{base}/reschedule", move).json()
    assert moved["end_at"] == "2027-01-12T14:30:00Z"
    last = doc.send("GET", f"/appointments/{appt_id}/history").json()[-1]
    assert (last["action"], last["reason"]) == ("rescheduled", "Clinic moved")


def test_changing_zone_keeps_time_off_on_the_same_local_day(doc: Doc) -> None:
    assert doc.block("2027-01-12T00:00", "2027-01-13T00:00", "Holiday").status_code == 201
    assert doc.save(WEEK, zone="America/New_York").status_code == 200
    block = doc.send("GET", "/doctor/blocks").json()[0]
    assert (block["start_at"], block["end_at"]) == ("2027-01-12T05:00:00Z", "2027-01-13T05:00:00Z")


def test_zone_change_that_moves_time_off_onto_a_booking_is_refused(doc: Doc) -> None:
    appt_id = doc.book(TUE_10 + timedelta(hours=5))  # 15:00 London, 10:00 New York
    assert doc.block("2027-01-12T10:00", "2027-01-12T11:00").status_code == 201
    response = doc.save(WEEK, zone="America/New_York")
    assert response.status_code == 409
    assert [c["id"] for c in error(response)["conflicts"]] == [appt_id]


def test_move_dates_stop_at_the_booking_horizon(doc: Doc) -> None:
    path = f"/doctor/appointments/{doc.book()}/slots?date=2027-05-11"
    assert doc.send("GET", path).status_code == 422


@pytest.mark.parametrize(
    "path",
    [
        "/doctor/calendar?from=9999-12-31&to=9999-12-31",
        "/doctor/calendar?from=0001-01-01&to=0001-01-02",
        "/appointments/99999999999999999999",
        "/doctor/appointments/99999999999999999999/slots?date=2027-01-12",
    ],
)
def test_extreme_values_are_refused_not_crashes(doc: Doc, path: str) -> None:
    assert doc.send("GET", path).status_code in (404, 422)


def test_extreme_block_dates_are_refused(doc: Doc) -> None:
    assert doc.block("9999-12-31T00:00", "9999-12-31T23:59").status_code == 422
    assert doc.send("DELETE", f"/doctor/blocks/{10**20}").status_code in (404, 422)
