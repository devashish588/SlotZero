"""The demo cast. Every name and detail is fictional."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time

from app.domain.scheduling import TimeRange, WeeklyHours

WEEKDAY_HOURS: WeeklyHours = {
    day: [TimeRange(time(9, 0), time(12, 0)), TimeRange(time(13, 0), time(17, 0))]
    for day in range(5)
}


@dataclass(frozen=True)
class PersonaSpec:
    key: str
    full_name: str
    role: str
    timezone: str
    specialization: str | None = None
    bio: str = ""
    minutes: int = 30
    hours: WeeklyHours | None = None


PERSONAS: tuple[PersonaSpec, ...] = (
    PersonaSpec(
        "meera",
        "Dr. Meera Sharma",
        "doctor",
        "Europe/London",
        "General Practitioner",
        "Thoughtful, patient-first consultations with a focus on everyday health.",
        30,
        WEEKDAY_HOURS,
    ),
    PersonaSpec(
        "alex",
        "Dr. Alex Morgan",
        "doctor",
        "America/New_York",
        "Family Medicine",
        "Preventive care and long-term family health.",
        30,
        WEEKDAY_HOURS,
    ),
    PersonaSpec("asha", "Asha Verma", "patient", "Asia/Kolkata"),
    PersonaSpec("sam", "Sam Taylor", "patient", "America/New_York"),
    PersonaSpec(
        "priya",
        "Dr. Priya Nair",
        "doctor",
        "Asia/Kolkata",
        "Dermatology",
        "Skin health, from everyday concerns to follow-up care.",
        15,
        WEEKDAY_HOURS,
    ),
    PersonaSpec(
        "oliver",
        "Dr. Oliver Bennett",
        "doctor",
        "Europe/London",
        "Cardiology",
        "Heart health reviews and second opinions.",
        60,
        WEEKDAY_HOURS,
    ),
    PersonaSpec(
        "maria",
        "Dr. Maria Santos",
        "doctor",
        "America/New_York",
        "Pediatrics",
        "Calm, unhurried care for children and their parents.",
        30,
        WEEKDAY_HOURS,
    ),
    PersonaSpec(
        "arjun",
        "Dr. Arjun Mehta",
        "doctor",
        "Asia/Kolkata",
        "Psychiatry",
        "Supportive conversations about mental health.",
        60,
        WEEKDAY_HOURS,
    ),
)
