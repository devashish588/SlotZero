from datetime import UTC, datetime

from app.services.ics import appointment_ics


def build(summary: str = "Appointment with Dr. Meera Sharma") -> str:
    return appointment_ics(
        appointment_id=42,
        start=datetime(2027, 1, 18, 10, 0, tzinfo=UTC),
        end=datetime(2027, 1, 18, 10, 30, tzinfo=UTC),
        updated=datetime(2027, 1, 11, 8, 0, tzinfo=UTC),
        summary=summary,
    )


def test_event_has_utc_times_and_a_stable_uid() -> None:
    lines = build().split("\r\n")
    assert lines[0] == "BEGIN:VCALENDAR" and lines[-2:] == ["END:VCALENDAR", ""]
    for expected in (
        "UID:appointment-42@slotzero",
        "DTSTART:20270118T100000Z",
        "DTEND:20270118T103000Z",
        "DTSTAMP:20270111T080000Z",
        "SUMMARY:Appointment with Dr. Meera Sharma",
    ):
        assert expected in lines


def test_special_characters_are_escaped() -> None:
    assert r"SUMMARY:A\, B\; C\\D\nE" in build("A, B; C\\D\nE")


def test_a_carriage_return_cannot_inject_a_line() -> None:
    assert "\r\nATTENDEE" not in build("x\r\nATTENDEE:evil")


def test_long_non_ascii_lines_fold_at_75_octets_and_unfold_cleanly() -> None:
    name = "Dr. " + "é" * 80
    text = build(name)
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    assert f"SUMMARY:{name}" in text.replace("\r\n ", "")
