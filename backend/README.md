# SlotZero v2 — backend

FastAPI + PostgreSQL API for conflict-free doctor appointments. See the
[v2 PRD](../docs/product/16-PRD-SLOTZERO-V2.md) for the full design.

## Layout

```text
app/
  core/          settings, injectable clock, errors, password hashing and tokens
  domain/        pure logic: strict IANA time zones, slot generation, policies (no DB/HTTP)
  db/            SQLAlchemy models, engine, unit_of_work, per-doctor advisory lock
  services/      auth, sessions, Postgres-backed rate limits
  api/           deps (current user, roles, CSRF), middleware (headers, error body), v1 routers
  schemas/       Pydantic request/response models
migrations/      Alembic; 0001 creates the schema incl. the no-overlap EXCLUDE constraint
scripts/         seed.py, create_doctor.py, local_pg.sh
tests/           unit/ (domain, security) and integration/ (Postgres, API)
```

## Run locally

```bash
uv sync
scripts/local_pg.sh start            # disposable Postgres 16 on :54329 (or: docker compose up db)
export DATABASE_URL=postgresql+psycopg://postgres@localhost:54329/slotzero SLOTZERO_ENV=dev
uv run alembic upgrade head
SLOTZERO_SEED_PASSWORD=demo-password-1 uv run python -m scripts.seed
uv run uvicorn app.main:app --reload --port 8000   # docs at http://localhost:8000/api/docs
```

## Test

```bash
TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:54329/slotzero_test uv run pytest -q
uv run ruff check . && uv run mypy app
```

Integration tests drop and recreate the `public` schema of the test database: never point
`TEST_DATABASE_URL` at real data.

## Guarantees enforced by the database

- `appointments_no_overlap`: `EXCLUDE USING gist (doctor_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status = 'confirmed')`
- `UNIQUE (patient_id, idempotency_key)`: a repeated booking request can't create a duplicate
- Case-insensitive unique emails, the three allowed zones, 15/30/60-minute lengths
