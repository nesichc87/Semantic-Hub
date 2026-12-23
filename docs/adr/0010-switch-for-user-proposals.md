# ADR 0010: User proposals behind a switch

- **Status:** Accepted
- **Date:** 2026-11-17

## Context

The plan was that logged-in users propose sources and admins approve them. A freshly installed instance, possibly public, should not open such functions before an admin has decided so.

## Decision

- Proposing sources by users is a setting, `user_proposals_enabled`, off by default. Admins switch it on the page "Settings" or with `PATCH /api/settings`.
- While it is on, users get the preview, the overlap check and "Propose"; their proposals are stored as `proposed` with the proposer's name.
- Admins can always add sources. They can approve a source in the same step (`"approve": true`, decided 2026-12-14).

## Alternatives considered

- **Proposals always open to logged-in users:** a fresh instance would accept proposals before anyone decided so. Rejected.

## Consequences

- In the delivered state, only admins add sources.
- A separate role for source owners who maintain only their own source is a possible later extension.
