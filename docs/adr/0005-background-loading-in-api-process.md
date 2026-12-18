# ADR 0005: Background loading in the API process, without a broker

- **Status:** Accepted
- **Date:** 2026-11-13

## Context

Loading a source can take seconds to minutes and must not block requests. The hub serves a small number of sources and admins.

## Decision

A worker thread with a queue in the API process loads catalog sources (`app/catalog/worker.py`). The status of each source and its load attempts are stored in the catalog.

- At start, all sources with status `approved`, `active`, `error` or `loading` are queued.
- A queued source is registered at once as a placeholder that answers its terms with `503`.
- If reloading an active source fails, the previous version stays registered and active; the failure is recorded with a status reason.

## Alternatives considered

- **Celery or RQ with Redis:** two more services, oversized for a few sources. Rejected.

## Consequences

- The hub must run as a single API process: several processes would have separate registries and workers. Scaling out needs a new decision.
