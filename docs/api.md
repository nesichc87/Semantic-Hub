[← Back to README](../README.md)

# REST API

The REST API is implemented using FastAPI.

Swagger UI: `/docs` (served from a local copy of `swagger-ui-dist` 5.17.14 in `app/static/swagger/`, Apache License 2.0, so it also works without network access; it contains a link back to the demo page)

## Current endpoints

### Health

```
GET /health
```

Returns the status of the application and of the source catalog database:

- `200` with `{"status": "ok", "database": "ok"}` if the database is reachable,
- `503` with `{"status": "degraded", "database": "unavailable"}` otherwise. The other endpoints keep working.

### Root

```
GET /
```

Returns basic application information.

### Demo page

```
GET /ui/
```

Serves a static demo page (HTML, CSS and JavaScript, no external dependencies). While typing, it requests suggestions from `/api/suggest`. On Enter or the resolve button, it resolves the identifier exactly via `/api/resolve/{semantic_id}` and shows the `original` and `iec61360` output side by side.

Features of the demo page:

- search field with live suggestions grouped by source
- exact resolution via button or Enter, including the 404 case with a hint for IDs that differ only in letter case
- `original` and `iec61360` output side by side, with a property table comparing source and IEC 61360 data types
- example identifiers for KBL, VEC, QUDT and DPPO
- a request line showing the current call; clearing the search field resets the page
- German and English user interface, switchable on the page; all texts are kept in `app/static/ui/i18n.js`, so further languages can be added there (a test checks that all languages define the same keys)
- links to the Swagger UI and back
- the files are served with `Cache-Control: no-cache`, so browsers always load the current version

### Semantic resolution

```
GET /api/resolve/{semantic_id}?format={original|iec61360}
```

Resolves a semantic identifier through the registered semantic sources and returns it in the requested format. If `format` is omitted, `original` is used.

Example:

```
GET /api/resolve/kbl%3AComponent?format=iec61360
```

Response:

```
{
  "semantic_id": "kbl:Component",
  "format": "iec61360",
  "result": { ... }
}
```

Error responses:

- `404` – the semantic identifier could not be resolved
- `422` – invalid request parameters (e.g. unsupported `format` value)
- `503` – the responsible semantic source could not be loaded or is still loading (e.g. no network access)

Properties are resolved with the same endpoint, e.g. `kbl:Part:Part_number` or `vec:partVersionPartNumber`. The answer has the same fields as for a concept and the same name, description and data type as shown in the `properties` of the concept; its own `properties` are empty.

For terms of catalog sources, `provenance` also contains `license` (as confirmed by the admin), `locations` (where the data was loaded from) and `loaded_at` (start of the load, ISO 8601 in UTC).

Both formats also contain the equivalents and the unit values of a term. In `original`, `equivalents` lists the targets as the source states them (full IRIs, or semantic identifiers from `code_links`), and `unit` has `symbol`, `quantity_kind`, `specific_unit_id` and `classification_system`. In `iec61360`, the equivalents are returned as `is_case_of` and the quantity kind as `unit.quantity_id`. `unit` is `null` for terms that are not units; a value that the source does not state clearly is `null` (see [Architecture](architecture.md#iec61360)). Example for `qudt:unit:A` in the format `iec61360`:

```
"is_case_of": ["https://si-digital-framework.org/SI/units/ampere"],
"unit": {
  "symbol": "A",
  "quantity_id": null,
  "specific_unit_id": "0112/2///62720#UAA101",
  "classification_system": "IEC CDD"
}
```

### Semantic suggestions

```
GET /api/suggest?query={text}
```

Searches all registered semantic sources for semantic identifiers matching the query. `query` is required and must not be empty.

Matching ignores case, spaces, underscores and hyphens, so `part version`, `part_version` and `PartVersion` find the same entries; resolution stays exact and case-sensitive. Results are ranked across sources by their best matching search text: exact matches first, then prefix matches, then substring matches, each sorted alphabetically by identifier. Properties are ranked the same way, but come after all matching concepts of all sources, because their names repeat a lot (e.g. `Part` in the KBL schema). Search texts are the names and labels each source type searches, e.g. the type names of the KBL schema or the names and labels of the QUDT units and the DPPO and VEC classes, and the names of the properties. A source that cannot be loaded is skipped.

Response:

```
{
  "query": "...",
  "results": [ ... ]
}
```


### Authentication

```
POST /api/auth/login
POST /api/auth/logout
GET  /api/auth/me
```

User accounts are created on the command line (see [Development](development.md#user-accounts)).

`POST /api/auth/login` expects `{"username": "...", "password": "..."}` and returns `{"username": "...", "role": "user"}` (role `user` or `admin`). It sets two cookies, both with `SameSite=Strict` and, if `SEMANTIC_HUB_COOKIE_SECURE` is on, `Secure`:

- `semantic_hub_session` – the session token, `HttpOnly`; the session ends after 12 hours or at logout,
- `semantic_hub_csrf` – a CSRF token the page can read.

Requests that change data (all methods except `GET`, `HEAD` and `OPTIONS`) must send the value of `semantic_hub_csrf` in the header `X-CSRF-Token`.

`POST /api/auth/logout` ends the session and removes both cookies (`204`). `GET /api/auth/me` returns name and role of the logged-in user.

Error responses:

- `401` – not logged in, or wrong name or password (the same answer for unknown names)
- `403` – missing or wrong `X-CSRF-Token`, or the endpoint needs the admin role
- `422` – login request without name or password
- `429` – too many failed logins for this name or address (5 within 15 minutes)
- `503` – the catalog database is not available

### Source catalog

```
GET  /api/sources
GET  /api/sources/{id}
POST /api/sources
POST /api/sources/preview
POST /api/sources/context
POST /api/sources/{id}/approve
POST /api/sources/{id}/reject
POST /api/sources/{id}/reload
POST /api/sources/{id}/disable
DELETE /api/sources/{id}
```

Sources added at runtime are kept in the catalog (see [Architecture](architecture.md#source-catalog)). QUDT, DPPO, VEC, KBL and SI are shipped as seed sources and appear here once they are activated (see [Seed sources](#seed-sources)).

`POST /api/sources` expects a catalog entry `{"type": "rdf" | "xsd" | "table", "config": {...}, "license": "..."}` (license optional, at most 200 characters) and stores it as `proposed` (`201`). Admins may always add sources, users only while the setting `user_proposals_enabled` is on. The account name is stored as `proposed_by`. Admins can add `"approve": true` to store the source as `approved` and queue it for loading in the same step; this needs a license (otherwise `422`), is refused for users (`403`) and answers `503` without storing anything while the source worker is unavailable.

What the list and the details show depends on the caller:

| Caller | Sources | `status_reason` | `proposed_by` | `loads` (details) |
|---|---|---|---|---|
| not logged in | `active` | – | – | – |
| user | `active` and own | own rejected only | own only | – |
| admin | all | yes | yes | latest 10 |

A source the caller may not see answers `404`, like an unknown one.

Admin actions:

- `approve` expects `{"license": "..."}` (at most 200 characters), stores it as the confirmed license and queues the source for loading (`202`). It also enables a `disabled` source again.
- `reject` expects `{"reason": "..."}` and works only for `proposed` sources.
- `reload` fetches the data again from the network instead of the cache (`202`).
- `disable` removes the source from resolution and suggestions; `approve` enables it again.
- `DELETE /api/sources/{id}` deletes a `disabled` or `rejected` source with its load attempts and cached files (`204`); this cannot be undone. Its source ID and prefix can be used again, e.g. to activate a seed source with its current configuration. In any other status it answers `409`; if the cached files cannot be removed, it answers `500` and the source is kept.

Approving a source (also with `"approve": true` when adding it) answers `409` if another catalog source that is not `rejected` uses the same location, unless the request contains `"confirm_duplicate": true`. For tables, the location and the sheet must both be the same. Locations are compared as written. Proposing a source without `approve` is not checked. The answer lists the matches:

```json
{
  "detail": {
    "message": "The source uses the same location as another source. Send confirm_duplicate=true to continue.",
    "duplicates": ["Location 'https://example.org/units.ttl' is already used by source 'qudt'"]
  }
}
```

Error responses:

- `401` – not logged in (all endpoints except the two `GET` endpoints)
- `403` – missing or wrong `X-CSRF-Token`, the admin role is needed, or user proposals are disabled
- `404` – unknown or hidden source
- `409` – source ID or prefix already taken, the location is used by another source and not confirmed, or the action is not allowed in the current status
- `422` – invalid entry, configuration or request body; for the preview and the context analysis also a location or data that cannot be fetched or used
- `503` – the catalog database, the source worker or (for the preview and the context analysis) the fetcher is not available

#### Preview

`POST /api/sources/preview` shows what a source would look like before it is proposed; nothing is stored, cached or registered. It is allowed for the same callers as `POST /api/sources`. The body contains either

- `{"location": "...", "format": "...", "source_id": "...", "prefix": "...", "table": {"sheet": "...", "header_row": 2, "delimiter": ";", "columns": {...}}}` – fetch and analyse a location; all fields except `location` are optional, or
- `{"entry": {"type": "...", "config": {...}}}` – load and check a complete catalog entry.

Without `format`, the format is taken from the file extension, then from the content type of the response (`turtle`, `json-ld`, `xml`, `xsd`, `xlsx`, `csv`). An ambiguous hint such as `.xml` gives no format; then `format` must be given. GitHub view links (`…/blob/…`) are fetched from the raw file.

For tables, `table` sets how the file is read: `sheet` (xlsx only; default: the first sheet), `header_row` (1-based; default: suggested), `delimiter` (csv only, one character; default: detected) and `columns`, the column mapping by header text with the keys `id` (required), `name`, `description` and `equivalence`. A given `columns` replaces the suggested mapping completely; without it, the mapping is suggested for the chosen sheet and header row. A header text that is not found answers `422`.

Response (`200`):

```json
{"entry": {...}, "complete": true, "facts": {...}, "concepts": 2, "examples": [...], "warnings": []}
```

- `entry` – the suggested (or given) catalog entry; add a `license` and send it to `POST /api/sources`.
- `facts` – what the analysis found, depending on the type (RDF: triples, most frequent types, other namespaces; XSD: target namespace, includes and imports; table: sheets, header row, columns with example values, row count). License hints from the file are only shown, never taken over. `null` for a given entry.
- `concepts`, `examples` – number of concepts and the first 8 of them (sorted, descriptions shortened to 160 characters).
- `complete` – `false` if no identifier column of a table was found; then `concepts` and `examples` are `null` and a warning asks to assign the column.
- `warnings` – conflicts with existing or reserved source IDs and prefixes (the same rules as `POST /api/sources`), other sources that use the same location (as when approving), or a note that they could not be checked.

The suggestion is a starting point: types, label and description predicates and the column mapping are derived from the data and should be checked. Data is fetched with the same limits as the source worker (see [Architecture](architecture.md#fetching-and-caching)). Problems with the location or the data answer `422` with a message; a location with a non-public address answers `422` without naming the address.

#### Context analysis

`POST /api/sources/context` lists the namespaces a JSON-LD context refers to and where their files can be fetched; nothing is stored. It is allowed for the same callers as the preview. The body is `{"location": "..."}`. The context is fetched like a preview location and read as plain JSON; imported contexts are listed but not fetched. The web application shows it on the page "From context" (see [Development](development.md#frontend)).

The response (`200`) has the form `{"namespaces": [{"namespace": "https://schema.org/", "prefix": "schema", "references": 36, "hits": [], "try_preview": true}], "imports": [], "warnings": []}`:

- `namespaces` – one row per namespace found in prefix definitions, scoped `@vocab` entries and full IRIs of terms; `prefix` is `null` if no prefix is bound to it. `references` counts the term definitions and `@vocab` entries that point to the namespace (datatypes in `@type` are not counted). Sorted by `references`, then by namespace.
- `hits` – known locations of the namespace's file, compared exactly: catalog sources the caller may see (with their `status`), seed sources (admins only), then the download table. Each hit has `origin` (`catalog`, `seed` or `table`), `source_id`, `status`, `locations`, `format` and `license`. Only RDF sources carry a namespace, so XSD and table sources are only found through the download table.
- `try_preview` – `true` if there is no hit; the namespace itself can then be tried as a location in the preview.
- `warnings` – a note if the catalog or the download table could not be used.

Problems with the location or the data answer `422` as in the preview, including data that is not a JSON-LD context.

### Overlap report

`GET /api/overlaps` (admins only) compares all registered sources. `POST /api/overlaps` compares one source with the other registered sources and lists only pairs with this source: either `{"source_id": "..."}` (admins only; a registered source is compared as it is, otherwise its catalog entry is loaded) or `{"entry": {"type": "...", "config": {...}}}` (same callers as the preview). A registered source with the same ID as the entry is not compared. Nothing is stored.

The response has four lists: `confirmed` (an equivalence of one source points to a concept of another, each pair once: `source_a`, `a`, `source_b`, `b`), `external` (equivalence targets in no compared source, counted per namespace: `namespace`, `references`; with `POST` only those of the compared source), `candidates` (concepts of different sources with the same name after normalization as in suggestions, without a confirmed link: `name` plus the pair; properties are not listed as candidates, but an equivalence that points to a property is confirmed) and `skipped` (`source`, `reason`). The built-in mock source is skipped as `unsupported`; sources that cannot be loaded are skipped as `failed`. XSD sources have no equivalences.

Error responses: `403` not allowed (user proposals disabled, or `source_id` without admin role), `404` unknown source ID, `422` neither or both of `source_id` and `entry`, an invalid entry, or data that cannot be fetched or loaded (blocked locations as in the preview), `503` source catalog not available (only for a source ID that is not registered).

### Seed sources

```
GET  /api/seed-sources
POST /api/seed-sources/{id}/activate
```

Admins only. Seed sources are shipped with the hub as an offer (`app/catalog/seed.json`: QUDT, DPPO, VEC, KBL and SI); nothing is activated automatically. The list shows each seed source with description, license, catalog entry and `in_catalog`. `activate` expects `{"license_confirmed": true}`, copies the entry into the catalog as `approved` with the license from the seed file and queues it for loading (`202`). If another source uses the same location, it also needs `"confirm_duplicate": true`, as when approving (see [Source catalog](#source-catalog)).

Error responses: `404` unknown seed source, `409` already in the catalog or location used by another source, `422` license not confirmed, `503` seed list, catalog database or source worker not available.

### Settings

```
GET   /api/settings
PATCH /api/settings
```

`GET` returns all settings to logged-in users, for now `{"user_proposals_enabled": false}`. `PATCH` (admins only) changes the settings given in the body, e.g. `{"user_proposals_enabled": true}`, and returns all settings. Values must have the exact type (`true`, not `"true"` or `1`); unknown settings answer `422`.
