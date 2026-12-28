from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import make_patient
from tests.integration.test_doctor_api import Doc, doc  # noqa: F401 - fixture

BOOKING = {"start_at": "2027-01-12T10:00:00Z", "idempotency_key": "n1"}


def book_as_asha(doc: Doc) -> int:  # noqa: F811
    doc.login("asha@test.dev")
    response = doc.send("POST", "/appointments", {"doctor_id": doc.meera.id, **BOOKING})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def inbox(doc: Doc, email: str) -> dict:  # type: ignore[type-arg]  # noqa: F811
    doc.login(email)
    return dict(doc.send("GET", "/notifications").json())


def test_a_booking_notifies_the_doctor_only(doc: Doc) -> None:  # noqa: F811
    appt_id = book_as_asha(doc)
    assert inbox(doc, "asha@test.dev") == {"unread": 0, "items": []}
    box = inbox(doc, "meera@test.dev")
    assert box["unread"] == 1
    item = box["items"][0]
    assert (item["action"], item["actor_name"], item["appointment_id"], item["read"]) == (
        "booked",
        "Asha Verma",
        appt_id,
        False,
    )
    assert item["new_start_at"] == "2027-01-12T10:00:00Z"


def test_a_doctors_changes_notify_the_patient_with_the_reason(doc: Doc) -> None:  # noqa: F811
    appt_id = book_as_asha(doc)
    doc.login("meera@test.dev")
    base = f"/doctor/appointments/{appt_id}"
    move = {"start_at": "2027-01-12T14:00:00Z", "reason": "Clinic moved"}
    assert doc.send("POST", f"{base}/reschedule", move).status_code == 200
    assert doc.send("POST", f"{base}/cancel", {"reason": "Unwell today"}).status_code == 200
    items = inbox(doc, "asha@test.dev")["items"]
    assert [(i["action"], i["reason"]) for i in items] == [
        ("cancelled", "Unwell today"),
        ("rescheduled", "Clinic moved"),
    ]
    assert items[1]["old_start_at"] == "2027-01-12T10:00:00Z"


def test_a_refused_change_notifies_nobody(doc: Doc) -> None:  # noqa: F811
    appt_id = book_as_asha(doc)
    move = {"start_at": "2027-01-12T10:05:00Z"}
    assert doc.send("POST", f"/appointments/{appt_id}/reschedule", move).status_code == 409
    assert inbox(doc, "meera@test.dev")["unread"] == 1


def test_marking_read_only_touches_my_own(doc: Doc) -> None:  # noqa: F811
    book_as_asha(doc)
    item_id = inbox(doc, "meera@test.dev")["items"][0]["id"]
    doc.login("asha@test.dev")
    assert doc.send("POST", "/notifications/read", {"ids": [item_id]}).status_code == 204
    assert inbox(doc, "meera@test.dev")["unread"] == 1
    assert doc.send("POST", "/notifications/read", {"ids": [item_id]}).status_code == 204
    box = inbox(doc, "meera@test.dev")
    assert box["unread"] == 0 and box["items"][0]["read"] is True


def test_mark_all_read(doc: Doc) -> None:  # noqa: F811
    appt_id = book_as_asha(doc)
    doc.send("POST", f"/appointments/{appt_id}/cancel")
    assert inbox(doc, "meera@test.dev")["unread"] == 2
    assert doc.send("POST", "/notifications/read", {"ids": None}).status_code == 204
    assert inbox(doc, "meera@test.dev")["unread"] == 0


def test_ics_is_for_the_two_people_involved(doc: Doc, db: Session) -> None:  # noqa: F811
    appt_id = book_as_asha(doc)
    path = f"/appointments/{appt_id}/calendar.ics"
    mine = doc.send("GET", path)
    assert mine.headers["content-type"].startswith("text/calendar")
    assert "attachment" in mine.headers["content-disposition"]
    assert "Appointment with Dr. Meera Sharma" in mine.text
    doc.login("meera@test.dev")
    assert "Appointment with Asha Verma" in doc.send("GET", path).text
    make_patient(db, email="sam@test.dev", password="password-123")
    db.commit()
    doc.login("sam@test.dev")
    assert doc.send("GET", path).status_code == 404
    doc.login("asha@test.dev")
    doc.send("POST", f"/appointments/{appt_id}/cancel")
    assert doc.send("GET", path).status_code == 404


def test_transitions_endpoint(doc: Doc) -> None:  # noqa: F811
    base = "/time/transitions?zone=Europe/London"
    found = doc.send("GET", f"{base}&from=2027-03-01&to=2027-04-01").json()
    assert found == [
        {
            "at": "2027-03-28T01:00:00Z",
            "date": "2027-03-28",
            "local_before": "01:00",
            "local_after": "02:00",
        }
    ]
    assert doc.send("GET", f"{base}&from=2027-01-01&to=2029-01-01").status_code == 422
    assert (
        doc.send("GET", "/time/transitions?zone=UTC&from=2027-03-01&to=2027-04-01").status_code
        == 422
    )


def test_notifications_need_sign_in(client: TestClient) -> None:
    assert client.get("/api/v1/notifications").status_code == 401
