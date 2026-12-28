# 2. A React app over a JSON API

**Status:** Accepted, 2026-12-28

## Context

v1 rendered pages on the server. v2 needed live slots, dialogs, a calendar and a chat panel.

## Decision

React and TypeScript call a versioned FastAPI API at `/api/v1`. TypeScript types are generated from the OpenAPI file, and CI fails if the two drift apart.

## Alternatives

- **Keep Jinja:** less code, but awkward for the interactive parts.
- **Next.js:** its server features would duplicate the Python API.

## Consequences

Frontend and backend are tested separately, and the API can serve another client. The first page load includes the app's JavaScript (126 KB compressed).
