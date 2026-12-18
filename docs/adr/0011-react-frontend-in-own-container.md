# ADR 0011: React frontend in its own container

- **Status:** Accepted
- **Date:** 2026-11-17 (build and tooling 2026-12-11)

## Context

Managing sources needs login, forms, a column mapping for tables, status lists and reports. The existing demo page is a single static page without a build step.

## Decision

- The web application is built with React, TypeScript and Vite and lives in `frontend/` in the same repository, with the same tags.
- It runs in its own container: a multi-stage build compiles it with Node.js, and nginx serves the result and forwards `/api` to the API. Browser and API share one origin, so cookies and CSRF protection work without CORS.
- The frontend is optional. `docker compose up` starts the API and the database; `docker compose --profile frontend up` adds the frontend.
- Tooling: Vitest with jsdom for tests, Oxlint for linting.

## Alternatives considered

- **Static pages without a build step:** hard to maintain at this size. Rejected.
- **htmx or Alpine.js:** htmx expects HTML fragments, while the API returns JSON. Rejected.
- **Building locally and copying `dist/` into the image:** needs Node.js on every machine that builds the image. Rejected.
- **ESLint:** more packages and configuration than Oxlint. Rejected; a later switch is possible.

## Consequences

- A second technology stack, a separate CI job and a third image.
- Node.js is needed only for developing the frontend, not for running the hub.
- The demo page stays as it is (see [ADR 0017](0017-demo-page-stays-simple.md)).
