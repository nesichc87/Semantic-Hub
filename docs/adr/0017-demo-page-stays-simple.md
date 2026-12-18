# ADR 0017: The demo page stays simple

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The demo page (`/ui`) was built for a demonstration: one static page with HTML, CSS and JavaScript, without external dependencies and without a build step, served by the API. The frontend (see [ADR 0011](0011-react-frontend-in-own-container.md)) now offers the same functions on its search page. The original plan was to move the demo page into the frontend after the release.

## Decision

- The demo page stays as simple as it is and is not developed further. It does not move into the frontend.
- It belongs to the lean mode without the frontend, so the hub can be shown and used with the API alone.
- New functions for searching and resolving go into the frontend only.

## Alternatives considered

- **Move the demo page into the frontend:** the hub would need the frontend container for any user interface. Rejected.
- **Develop both further:** the same functions twice. Rejected.

## Consequences

- There are two user interfaces with overlapping functions and different looks.
- The demo page may fall behind the frontend in features; that is intended.
