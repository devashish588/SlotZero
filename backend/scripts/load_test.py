"""Load test: many patients book one slot at the same instant; exactly one must win.

  python -m scripts.load_test prepare --doctor-email meera@slotzero.demo --count 50 --out s.json
  python -m scripts.load_test run --base-url http://localhost:8000 --sessions s.json \
      --start-at 2027-01-12T10:00:00Z
  python -m scripts.load_test cleanup

``prepare`` and ``cleanup`` use DATABASE_URL directly and only ever touch users whose
email starts with ``loadtest-``. ``run`` talks to the API over HTTP.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import httpx2
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.security import UNUSABLE_PASSWORD
from app.db.engine import make_engine, make_sessionmaker, unit_of_work
from app.db.models import User
from app.services import auth

PREFIX = "loadtest-"


def prepare(
    factory: sessionmaker[Session],
    *,
    doctor_email: str,
    count: int,
    out: Path,
    now: datetime,
) -> None:
    with unit_of_work(factory) as db:
        doctor = db.scalar(
            select(User).where(
                func.lower(User.email) == auth.normalize_email(doctor_email),
                User.role == "doctor",
            )
        )
        if doctor is None:
            raise SystemExit(f"No doctor with email {doctor_email}")
        sessions = []
        for i in range(count):
            email = f"{PREFIX}{i}@slotzero.test"
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(
                    full_name=f"Load Tester {i}",
                    email=email,
                    password_hash=UNUSABLE_PASSWORD,
                    role="patient",
                    timezone="Asia/Kolkata",
                    sandbox_id=doctor.sandbox_id,
                    created_at=now,
                )
                db.add(user)
                db.flush()
            token, csrf = auth.create_session(db, user_id=user.id, now=now, days=1)
            sessions.append({"token": token, "csrf": csrf})
        data = {"doctor_id": doctor.id, "sessions": sessions}
    out.write_text(json.dumps(data))
    out.chmod(0o600)  # the file holds live session tokens


def cleanup(factory: sessionmaker[Session]) -> int:
    with unit_of_work(factory) as db:
        ids = db.scalars(delete(User).where(User.email.like(f"{PREFIX}%")).returning(User.id)).all()
    return len(ids)


@dataclass(frozen=True)
class Summary:
    by_outcome: dict[str, int]
    p50_ms: float
    p95_ms: float

    @property
    def verdict_ok(self) -> bool:
        return self.by_outcome.get("201 created", 0) == 1 and set(self.by_outcome) <= {
            "201 created",
            "409 SLOT_TAKEN",
        }


def summarize(results: list[tuple[int, str, float]]) -> Summary:
    outcomes = Counter(
        "201 created" if status == 201 else f"{status} {code}".strip()
        for status, code, _ in results
    )
    times = sorted(ms for _, _, ms in results)
    p95 = times[min(len(times) - 1, int(round(0.95 * (len(times) - 1))))]
    return Summary(dict(outcomes), statistics.median(times), p95)


async def fire(
    base_url: str,
    data: dict[str, object],
    start_at: str,
    bypass_token: str | None,
) -> list[tuple[int, str, float]]:
    sessions: list[dict[str, str]] = data["sessions"]  # type: ignore[assignment]
    doctor_id = data["doctor_id"]
    gate = asyncio.Event()

    async def one(i: int, session: dict[str, str]) -> tuple[int, str, float]:
        headers = {
            "X-CSRF-Token": session["csrf"],
            "Cookie": f"slotzero_session={session['token']}",
        }
        if bypass_token:
            headers["x-vercel-protection-bypass"] = bypass_token
        async with httpx2.AsyncClient(base_url=base_url, headers=headers, timeout=60) as client:
            await gate.wait()
            started = time.perf_counter()
            response = await client.post(
                "/api/v1/appointments",
                json={
                    "doctor_id": doctor_id,
                    "start_at": start_at,
                    "idempotency_key": f"load-{i}-{time.time_ns()}",
                },
            )
            elapsed = (time.perf_counter() - started) * 1000
        code = ""
        if response.status_code >= 400:
            try:
                code = response.json()["error"]["code"]
            except (ValueError, KeyError):
                code = "UNKNOWN"
        return response.status_code, code, elapsed

    tasks = [asyncio.create_task(one(i, s)) for i, s in enumerate(sessions)]
    await asyncio.sleep(0.2)
    gate.set()
    return list(await asyncio.gather(*tasks))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--doctor-email", required=True)
    p.add_argument("--count", type=int, default=50)
    p.add_argument("--out", type=Path, required=True)
    r = sub.add_parser("run")
    r.add_argument("--base-url", required=True)
    r.add_argument("--sessions", type=Path, required=True)
    r.add_argument("--start-at", required=True)
    r.add_argument("--bypass-token", default=os.environ.get("VERCEL_AUTOMATION_BYPASS_SECRET"))
    sub.add_parser("cleanup")
    args = parser.parse_args(argv)

    if args.command == "run":
        data = json.loads(args.sessions.read_text())
        results = asyncio.run(fire(args.base_url, data, args.start_at, args.bypass_token))
        summary = summarize(results)
        print(f"requests: {len(results)}")
        for outcome, count in sorted(summary.by_outcome.items()):
            print(f"  {outcome}: {count}")
        print(f"latency p50={summary.p50_ms:.0f}ms p95={summary.p95_ms:.0f}ms")
        print("PASS: exactly one booking won" if summary.verdict_ok else "FAIL")
        return 0 if summary.verdict_ok else 1

    factory = make_sessionmaker(make_engine(get_settings()))
    if args.command == "prepare":
        prepare(
            factory,
            doctor_email=args.doctor_email,
            count=args.count,
            out=args.out,
            now=SystemClock().now(),
        )
        print(f"Prepared {args.count} sessions in {args.out}")
    else:
        print(f"Removed {cleanup(factory)} load-test users")
    return 0


if __name__ == "__main__":
    sys.exit(main())
