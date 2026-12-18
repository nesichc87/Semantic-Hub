# ADR 0006: Own accounts with two roles, session tokens instead of JWT

- **Status:** Accepted
- **Date:** 2026-11-13

## Context

Proposing a source needs a login; approving it is reserved for admins. No external identity provider is available.

## Decision

- Accounts are stored in the catalog database with the roles `user` and `admin`. They are managed on the command line (`python -m app.cli`); there is no self-registration.
- Passwords are hashed with Argon2.
- A login creates a session with a random token, stored only as a SHA-256 hash and valid for 12 hours. The token is sent as an `HttpOnly` cookie.
- Changing requests are protected against cross-site request forgery by a second, readable cookie whose value must be repeated in the header `X-CSRF-Token`. Both cookies use `SameSite=Strict`.
- Failed logins are limited per name and per address (5 within 15 minutes).

## Alternatives considered

- **JWT:** harder to revoke, no benefit here. Rejected.
- **OAuth through an external provider (e.g. GitHub):** dependency on an external service and more setup. Open for later.
- **Basic authentication in a reverse proxy:** no roles in the application. Rejected.

## Consequences

- Security duties are in the hub's own code: password hashing, session handling, CSRF protection and rate limiting.
- The rate limit is kept in memory of the single process (see [ADR 0005](0005-background-loading-in-api-process.md)) and starts over after a restart.
- Behind HTTPS, `SEMANTIC_HUB_COOKIE_SECURE` must be switched on.
