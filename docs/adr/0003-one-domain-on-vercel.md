# 3. Frontend and API on one domain

**Status:** Accepted, 2026-12-28

## Context

Sign-in uses an HttpOnly cookie. Across two domains that needs CORS and third-party cookies, which browsers increasingly block.

## Decision

One Vercel project runs two services: `/api/*` goes to FastAPI and everything else to the static app.

## Alternatives

- **Two projects with CORS:** more settings, weaker cookies.
- **Tokens in local storage:** readable by any injected script.

## Consequences

Cookies stay first-party and `SameSite`. The local dev server proxies `/api` the same way. This layout hasn't been deployed yet.
