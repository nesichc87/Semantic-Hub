# ADR 0004: All external data through a central SafeFetcher

- **Status:** Accepted
- **Date:** 2026-11-13

## Context

With sources added by users, the server fetches content from addresses it does not control. Risks are requests to internal addresses (server-side request forgery), very large responses and prepared XML documents. The earlier source clients also accepted `file://`.

## Decision

All external data of catalog sources, of the preview and of the context analysis is fetched through `SafeFetcher` (`app/fetch/safe_fetcher.py`):

- Only `http` and `https` URLs without credentials; `file://` is rejected.
- Every resolved address must be globally reachable unicast. The connection goes to the checked address, so a second DNS lookup cannot lead to an internal one; the host name is kept for the `Host` header, SNI and the certificate check.
- Redirects are followed manually (at most 5), each target is checked like a new URL.
- Limits: 50 MB per response, 30 s per connection or read step, 120 s in total.
- HTML pages are rejected.

XML is parsed with defusedxml, and documents with a DTD are rejected. JSON-LD contexts are read as plain JSON; remote contexts are never loaded.

## Alternatives considered

- **Protection by network rules of the container only:** does not help without Docker and does not protect against XML attacks. Rejected.
- **Check the address, then connect normally:** leaves a gap for DNS rebinding. Rejected.
- **A third-party library for pinned connections:** one more dependency for a small amount of code. Rejected.

## Consequences

- Proxies are not supported, because the connection goes directly to the checked address.
- Local files cannot be used as sources; offline use relies on the file cache (see [ADR 0003](0003-raw-data-in-file-cache-index-in-memory.md)).
- Tests use a local test server and invented host names that resolve to blocked and allowed addresses.
