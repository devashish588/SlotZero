# SlotZero — Setup and Deployment Runbook

## v2 setup (React + FastAPI + PostgreSQL) — 2026-12-28

**Local, one command:** `docker compose up` (Postgres 16, API on :8000 with migrations and seed,
Vite dev server on :5173). Verified on 2026-12-28 for `db` + `backend` (migrate, seed, health,
login). The `frontend` container wasn't exercised in the build sandbox because it can't reach npm
from inside containers there; `npm run dev` on the host was verified.

**Without Docker:** see `backend/README.md` (`scripts/local_pg.sh start`, `alembic upgrade head`,
`python -m scripts.seed`, `uvicorn`), then `cd frontend && npm ci && npm run dev`.

**Tests:** backend `uv run pytest` (needs `TEST_DATABASE_URL`), frontend `npm test`,
end-to-end `npm run e2e` (starts uvicorn and `vite preview`; needs `E2E_DATABASE_URL`).

**Deployment (Vercel Services + Neon):** `vercel.json` routes `/api/*` to the FastAPI service and
everything else to the Vite app on one domain. Required, by the user:

1. Create a Neon Postgres database and set its pooled connection string as `DATABASE_URL` in Vercel,
   for the environments that build v2 (Production and Preview).
2. Nothing to do for tables: every build runs `scripts/migrate.py` first (`[tool.vercel.scripts]` in
   `backend/pyproject.toml`). A failed migration, or a missing `DATABASE_URL`, stops the build.
   Demo people are created per visitor, so no seeding is needed.
3. Vercel Root Directory: empty (the repository root). Done on 2026-12-29; it was `slotzero-mvp`.
   Pushing to `master` deploys the live site.
4. For the assistant: add a Claude API key with a spending limit as `ANTHROPIC_API_KEY` in Vercel.
   Without it the rest of the app works and the chat says it's unavailable.

**If a deployment fails within seconds**, check Root Directory: it must be empty (the repository
root). Builds failed this way from the commit that removed `slotzero-mvp/`. Vercel's error was
"Root Directory not found". The same code builds with
`vercel build` from the root (checked 2026-12-28).

**Roll back:** in Vercel, open Deployments, pick an earlier Production deployment and choose Instant
Rollback. The last v1 deployment is commit `39c555c`.

**Reset the shared demo accounts:** `uv run python -m scripts.reset_demo --yes`. This deletes every
account outside the visitors' sandboxes, registered ones included.

Status, 2026-12-29: **the v2 preview is deployed and tested** with a Neon database
([results](../verification/V2-LOAD-TEST.md)). `DATABASE_URL` is set for
Production and Preview, which share one database for now. Not set yet:
`ANTHROPIC_API_KEY`, so the assistant is off. `regions` in `vercel.json` matches the database's
region; change both together.

The v1 runbook is in [docs/v1](../v1/operations/09-SETUP-AND-DEPLOYMENT.md).
