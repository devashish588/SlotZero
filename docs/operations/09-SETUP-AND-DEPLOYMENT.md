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

1. Create a Neon Postgres database (Vercel → Storage), so `DATABASE_URL` is set for Preview.
2. Add the same `DATABASE_URL` as a GitHub Actions secret; `.github/workflows/db.yml` then
   migrates on push (and seeds on manual run).
3. Create a second Vercel project for v2 from the same repository, leaving Root Directory at its
   default (the repository root). The original project keeps `slotzero-mvp` as its Root Directory
   and goes on serving v1 from `master`, so its builds of this branch are expected to fail.
4. For the assistant: add a Claude API key with a spending limit as `ANTHROPIC_API_KEY` in Vercel.
   Without it the rest of the app works and the chat says it's unavailable.

**If a deployment fails within seconds**, check Root Directory: it must be empty (the repository
root). Builds failed this way from the commit that removed `slotzero-mvp/`. Vercel's error was
"Root Directory not found". The same code builds with
`vercel build` from the root (checked 2026-12-28).

**If the "Database migrations" job passes but its steps say "skipped"**, the `DATABASE_URL`
repository secret is missing on GitHub. Vercel's own copy isn't visible to GitHub.

**Reset the shared demo accounts:** `uv run python -m scripts.reset_demo --yes`. This deletes every
account outside the visitors' sandboxes, registered ones included.

Status: **not yet deployed or verified** — pending those steps.

The v1 runbook is in [docs/v1](../v1/operations/09-SETUP-AND-DEPLOYMENT.md).
