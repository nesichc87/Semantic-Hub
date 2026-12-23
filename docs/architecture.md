[← Back to README](../README.md)

# Architecture

The project follows a layered architecture that separates the REST API from semantic resolution, the individual semantic sources and the output formatting.

The reasons for the main design decisions are recorded as [architecture decision records](adr/README.md).

```
                 REST API (FastAPI)
                        │
                        ▼
                   API Routes
                        │
                        ▼
                Semantic Resolver
                        │
                        ▼
                Semantic Registry
                        │
                        ▼
                 Catalog sources
           (RDF, XSD, table; e.g. QUDT,
                 DPPO, VEC, KBL)
                         │
                         ▼
              Internal Semantic Model
  (concepts, properties, provenance, equivalents, unit values)
                         │
                         ▼
                     Formatter
               (original / iec61360)
                         │
                         ▼
                   API response
```

Semantic sources are implemented behind a common interface and map their source information into the internal semantic model. Source provenance is kept in the model.

The formatters operate on the internal semantic model rather than on source-specific data. This is intended to allow additional sources to reuse the existing output formats. With VEC as a second, differently modelled source (OWL ontology instead of XSD, ontology-native property identifiers instead of composed ones), the existing formatters, resolver and API endpoints could be reused without changes. The same applied to QUDT and DPPO.

A mock source is additionally available for development and testing.

This allows the Semantic Hub to support additional semantic sources without requiring a separate REST service for every source.

## Request flow

```
HTTP Request
     │
     ▼
FastAPI / API Route
     │
     ▼
Semantic Resolver
     │
     ▼
Semantic Registry  →  responsible semantic source
     │
     ▼
Internal Semantic Model
     │
     ▼
Formatter (original / iec61360)
     │
     ▼
JSON Response
```

Example requests:

```
GET /api/resolve/kbl:Component?format=original
GET /api/resolve/kbl:Component?format=iec61360
```

If no format is given, `original` is used.

Response structure:

```
{
  "semantic_id": "kbl:Component",
  "format": "original",
  "result": { ... }
}
```

The content of `result` depends on the requested format. For `kbl:Component`, both formats return the 16 properties of the KBL type, including inherited elements.

In the `iec61360` format, only supported data types are mapped (currently `xs:string` → `STRING`, `xs:boolean` → `BOOLEAN`). Unsupported or complex types are returned with `data_type: null`; the property itself is kept.

Unknown semantic identifiers result in HTTP 404. If the responsible source cannot be loaded, the API returns HTTP 503.

## Source abstraction

Semantic sources implement a common interface (`app/sources/base.py`):

```python
class SemanticSource(ABC):

    @abstractmethod
    def can_resolve(self, semantic_id: str) -> bool:
        ...

    @abstractmethod
    def resolve(self, semantic_id: str) -> SemanticConcept:
        ...

    @abstractmethod
    def suggest(self, query: str) -> list[str]:
        ...
```

- `can_resolve()` is used by the Registry to determine which source is responsible for a semantic identifier.
- `resolve()` returns a concept of the internal semantic model (`SemanticConcept`) for an identifier.
- `suggest()` returns semantic identifiers matching a search query.

This avoids coupling the REST API directly to individual semantic dictionaries.

## Resolver

The Resolver is responsible for resolving a semantic identifier through the registered semantic sources.

```
Semantic ID
     │
     ▼
  Registry
     │
     ▼
 matching source
     │
     ▼
  Resolver
     │
     ▼
 semantic information
```

The resolver is intentionally separated from the HTTP layer so that the resolution logic can also be used independently of the REST API.

## Registry

The Registry maintains the available semantic sources, each identified by a source ID.

Sources can be registered, replaced and removed at runtime:

```python
registry.register("kbl", kbl_source)   # appended; the source ID must be new
registry.replace("kbl", new_source)    # same position, so priority and order are kept
registry.unregister("kbl")
registry.source_ids()                  # source IDs in registration order
```

`replace` and `unregister` raise `ValueError` for an unknown source ID.

The sources are kept in an immutable tuple. A change builds a new tuple under a lock and swaps it in (copy-on-write). Resolution and suggestions work on the tuple that was current when they started, without locking, so a running request is not affected by a concurrent change.

The Registry uses `can_resolve()` to determine which source is able to resolve a given semantic identifier. If several sources can, the first one in registration order is used.

For suggestions, the Registry asks every registered source for ranked suggestions (`suggest_ranked`, pairs of rank and identifier) and orders them across sources by rank (exact, prefix, substring, see `app/sources/ranking.py`), then alphabetically by identifier. Properties get the rank of their match plus `PROPERTY_OFFSET`, so they come after all matching concepts (see [ADR 0022](adr/0022-properties-as-resolvable-terms.md)). The default `suggest_ranked` of `SemanticSource` gives every result of `suggest` the rank `UNRANKED`; such results come last, in registration order of the sources and in the order each source returned them. The generic source types report ranks, so all real sources do; only the built-in mock source does not.

If a source fails (e.g. because its source data cannot be loaded), it is skipped and a warning with its source ID is logged, so the suggestions of the other sources are still returned.

This provides an extensible mechanism for adding additional semantic resources.

## Formatter

The paper describes the use of a Formatter as part of the Retrieval Service. In this implementation, formatters convert a concept of the internal semantic model into an API representation. They operate on the internal model, not on source-specific data.

Two formats are currently available (`?format=` parameter):

### `original` (default)

Source-oriented, normalized representation of the internal semantic model, including properties, semantic identifiers, type references and source provenance.

This is not an unchanged serialization of the source (e.g. not the original KBL XSD).

It also contains `equivalents` (targets as the source states them: full IRIs from `equivalence`, or semantic identifiers from `code_links`) and `unit` (`symbol`, `quantity_kind`, `specific_unit_id`, `classification_system`, or `null` for concepts that are not units).

### `iec61360`

Minimal IEC 61360-oriented representation. This is **not** a complete or conformant IEC 61360 implementation.

Output fields per concept and property:

| Field | Content |
|---|---|
| `semantic_id` | semantic identifier |
| `preferred_name` | name of the concept or property |
| `definition` | description, if available |
| `data_type` | mapped IEC 61360 data type, or `null` |
| `unit` | unit, if available |
| `source_of_definition` | source from the provenance, if available |

A property resolved on its own is returned in the same model as a concept, with the data type of the property and without `properties`.

Concepts additionally contain their `properties` and a `data_type`. The concept's `data_type` is set for value types (e.g. KBL simple types, using their base type) and is `null` for concepts that are described by properties (e.g. KBL complex types, VEC and DPPO classes). It is mapped with the same rules as property data types.

Concepts also contain `is_case_of` and `unit` (see [ADR 0021](adr/0021-equivalents-and-unit-values.md)):

- `is_case_of` lists the equivalents of the concept. The name follows the attribute `isCaseOf` of a concept description in the AAS metamodel (IDTA-01001), a reference to an external definition the concept is compatible with.
- `unit` holds the values of a unit of measurement, named after the data specification for units of measurement of the AAS (`DataSpecificationUoM`, IDTA-01003-b): `symbol`, `quantity_id` (the quantity kind), `specific_unit_id` (the ID of the unit in a classification system) and `classification_system`. It is `null` for concepts that are not units.

A value that the source does not state clearly (e.g. several quantity kinds for one unit) is `null`. The output follows the names of these specifications, but it is not a concept description of the AAS and does not claim conformance.

Data type mapping (`app/formatter/iec61360_types.py`):

| Source type | IEC 61360 data type |
|---|---|
| `xs:string` / `string` | `STRING` |
| `xs:boolean` / `boolean` | `BOOLEAN` |
| all other types (numeric XSD types, complex types, unknown or missing types) | `null` |

Unsupported types are not guessed. Properties with an unsupported type are kept in the output and returned with `data_type: null`.

## Fetching and caching

External content for the generic source types is loaded through two building blocks in `app/fetch/`; the source worker (see below) uses both.

**`SafeFetcher`** (`safe_fetcher.py`) is a fetch function of the form `fetcher(location, format) -> bytes`:

- Only `http` and `https` URLs without credentials are allowed; `file://` is rejected.
- The host name is resolved, and every address must be globally reachable unicast (no loopback, private, link-local, shared, multicast or reserved addresses). The connection then goes to a checked address, so a second DNS lookup cannot lead to an internal address; the host name is kept for the `Host` header and, with HTTPS, for SNI and the certificate check.
- Redirects are followed manually (at most 5), and every target is checked like a new URL.
- Limits: 50 MB per response (checked while reading), 30 s per connection or read step, 120 s in total including redirects.
- HTML pages (`text/html`, `application/xhtml+xml`) are rejected; other content types are accepted. Some servers send data only if `Accept` names exactly one media type and an HTML page otherwise (e.g. `https://vocabulary.uncefact.org/untp/`, checked in December 2026). After an HTML page, the request is therefore repeated with one media type at a time: the type of the format (`turtle`, `json-ld`, `xml`), or, without a format, `text/turtle`, `application/ld+json` and `application/rdf+xml` in turn. Each attempt is checked like a new request and all attempts share the total time limit; other errors are not repeated (`HTMLPageError`).
- Errors raise `FetchError` (a `RuntimeError`, reported as an unavailable source); disallowed URLs or addresses raise its subclass `BlockedAddressError`.
- Proxies are not supported.
- `fetch(location, format=None)` returns the body together with the content type (`FetchResult`); without a format it accepts all RDF formats. The source preview uses it to detect the format.

**`SourceCache`** (`cache.py`) keeps the latest raw data per source and location as `<root>/<source id>/<SHA-256 of the location>.data`, with a `.json` file holding location, format, fetch time (UTC), SHA-256 and size. `cache.fetcher(source_id, fetch, refresh=False)` returns a fetch function that uses the cached state if present and otherwise fetches and stores; with `refresh=True` it always fetches. A failed fetch leaves the cached state unchanged. `clear(source_id)` removes all files of a source. Files are written atomically, and source IDs are restricted to lowercase letters, digits, `.`, `_` and `-`.

## Source catalog

The catalog in `app/catalog/` holds the generic sources with their configuration and status, never their triples. It is built with SQLAlchemy; migrations use Alembic.

- Table `sources`: source ID, type (`rdf`, `xsd`, `table`), configuration as given, prefixes, status, status reason, license, creation and update time, and the account that proposed it.
- Table `source_loads`: load attempts per source (start, end, outcome, message, loaded from cache).
- Status values: `proposed`, `approved`, `loading`, `active`, `error`, `rejected`, `disabled`.
- `SourceCatalog.add` validates an entry `{"type": ..., "config": {...}}` with the source factory without loading it and stores it as `proposed`, or with `approved=True` (which needs a license) as `approved` in the same transaction. A source ID that already exists, or a prefix that equals, starts with or is the start of an existing or reserved prefix (e.g. `qudt:` and `qudt:unit:`), raises `CatalogConflictError`.
- Seed list (`seed.json`): sources shipped as an offer. `activate_seed` copies one into the catalog as `approved` once its license is confirmed; `preselect_seed` activates the sources listed in `SEMANTIC_HUB_SEED_SOURCES` at the first start. Nothing is activated automatically otherwise.
- Download table (`downloads.json`, `downloads.py`): namespace → file location, with an optional format and license note, for namespaces whose file is not at the namespace URL. It is maintained in the repository (currently one entry: schema.org, whose namespace URL returns an HTML page) and read at start (`app.state.downloads`); a broken file only removes its hits. `find_locations` looks up a namespace exactly in catalog sources, seed sources and the table; only RDF configurations carry a namespace.
- Status changes follow a fixed table: `proposed` → `approved` or `rejected`; `approved` → `loading` or `disabled`; `loading` → `active` or `error`; `active` and `error` → `loading` or `disabled`; `disabled` → `approved`. `rejected` is final. Other changes raise `ValueError`.
- `SourceCatalog.delete` removes a source with its load attempts, only in the status `disabled` or `rejected` (`DELETABLE_STATUSES`), when no load job can be running. Before that, `SourceWorker.forget` unregisters the source and clears its cached files, so that a source added later with the same ID never gets old data (see [ADR 0023](adr/0023-deleting-sources.md)).
- The source ID and prefix of the built-in mock source (`mock`, `mock:`) are reserved.

The **source worker** (`worker.py`) loads catalog sources into the registry in a background thread. At start, all sources with status `approved`, `active`, `error` or `loading` are queued. A queued source is registered at once as a placeholder (`app/sources/unavailable.py`) that answers its terms with 503. Loading reads through the file cache (network only if nothing is cached, or always when reloading) and records each attempt in `source_loads`, including whether it came from the cache. On success the source replaces the placeholder and becomes `active`. A failed first load sets `error` and keeps the placeholder; a failed reload of an active source keeps the previous version active and notes the failure in the status reason. The worker runs in the API process; several API processes would have separate registries.

Each loaded source is wrapped in `ProvenanceSource` (`app/sources/provenance.py`), which adds `license`, `locations` and `loaded_at` to the provenance of every resolved concept and property without changing the source itself. Everything else is passed on to the wrapped source: `suggest_ranked` explicitly, because `SemanticSource` defines a default for it, and all other attributes, such as `names`, `find` and `equivalents`, through `__getattr__`, so that ranked suggestions and the overlap report treat a loaded source like the wrapped one. Disabling a source removes it from the registry (`SourceWorker.remove`).

The endpoints in `app/api/routes/sources.py` and `settings.py` expose the catalog, the seed list and the settings (see [REST API](api.md#source-catalog)). Who sees what is decided in one place (`_visible`): everyone sees active sources, users also their own proposals, admins everything. Status reasons may contain host names or paths, so users only see the reason an admin gave when rejecting their own proposal.

## Source preview

The preview (`POST /api/sources/preview`, see [REST API](api.md#preview)) suggests a catalog entry for a location and samples it, without storing, caching or registering anything. Its building blocks are plain functions in `app/sources/generic/`:

- `formats.py` detects the format from the file extension or the content type and rewrites GitHub view links to raw files. Ambiguous hints (`.xml`, `application/xml`) give no format instead of a guess.
- `analyzer.py` suggests configurations (`suggest_rdf_config`, `suggest_xsd_config`, `suggest_table_config`) and collects facts (`describe_rdf`, `describe_xsd`, `describe_table`). For RDF it takes the most frequent namespace of typed subjects, `owl:Class` or `rdfs:Class` (else the most frequent type) and only those label and description predicates the concepts actually use; plain-text descriptions such as `qudt:plainTextDescription` come before ones that may contain markup. For tables it finds the header row and suggests the column mapping; without a unique identifier column it suggests none. `sample_entry` builds a source from an entry, counts its concepts with `semantic_ids()` and resolves the first eight.
- Tables are read by `read_table` in `table.py`, the same function the table source type uses, so the same size and row limits apply.

The route fetches the location once through the `SafeFetcher` (`app.state.fetcher`), analyses the bytes and lets the source load them from memory; further files (XSD includes and imports, more RDF locations) are fetched through the `SafeFetcher` as well. Conflicts are checked with `SourceCatalog.conflicts(entry)`, which applies the same rules as `add` without storing.

The context analysis (`POST /api/sources/context`, see [REST API](api.md#context-analysis)) uses `context.py`: `describe_context` reads a JSON-LD context as plain JSON (remote contexts are never loaded) and lists its namespaces from prefix definitions, scoped `@vocab` entries and full IRIs, with the number of references. The route fetches the context through the `SafeFetcher` and adds the hits of `find_locations` for each namespace, using only the catalog sources the caller may see (`_visible`) and, for admins, the seed list. Whether a namespace URL itself delivers data is checked with the preview, not by a separate request.

## Overlap report

`app/registry/overlaps.py` builds the report as a pure function `overlap_report(sources, candidate=None)` over pairs of source ID and source, usually `SemanticRegistry.sources()`. A source is compared if it offers `names()` (names per semantic identifier: labels in the configured languages or else the short name for RDF, the name column for tables, the type name for XSD) and `find(reference)` (the semantic identifier of the concept or property a full IRI or an identifier refers to, exact like `resolve`; `names()` leaves properties out, so they are no candidates); `equivalents()` is optional. Equivalence targets that another compared source finds are confirmed; targets that no compared source finds count as external per namespace (`namespace_of`: an IRI up to its last `/` or `#`, an identifier up to its first `:`). Names are compared after the normalization of suggestions (`_normalize` in `ranking.py`). Sources without these methods (the built-in mock source) are skipped as `unsupported`, sources that fail to load as `failed` (logged).

The endpoints in `app/api/routes/overlaps.py` (see [REST API](api.md#overlap-report)) take the registry from `app.state.registry`. With a candidate, only pairs with it are reported, and the other sources look for their targets only in the candidate. A candidate that is not registered is built with `create_source` and loaded before the report, so that its errors are answered with 422 instead of being skipped. The preview does not include overlaps, so it stays fast.

## User accounts and login

`app/auth/` adds user accounts with the roles `user` and `admin`. Its tables (`users`, `sessions`, `settings`) live in the catalog database and are created by the same migrations. Accounts are managed on the command line (`app/cli.py`); there is no registration endpoint.

- Passwords are stored as Argon2 hashes (`argon2-cffi`). For unknown names, login checks against a dummy hash, so that known and unknown names take about the same time and get the same `401`.
- A login creates a session. The session token and a separate CSRF token are random (`secrets.token_urlsafe(32)`); the database keeps only their SHA-256 hashes. A session ends after 12 hours, at logout, or when its user is disabled.
- The session token is sent as an `HttpOnly` cookie, the CSRF token as a second cookie the page can read; both have `SameSite=Strict`. Requests that change data must repeat the CSRF token in the header `X-CSRF-Token`, which another site can neither read nor set.
- Failed logins are counted per name and per address (5 within 15 minutes, then `429`). The counters are kept in memory: they are lost on restart, and behind a proxy all clients share one address.
- The setting `user_proposals_enabled` (default off) is stored in the `settings` table and decides whether users may propose sources; admins change it with `PATCH /api/settings`.
- Without the catalog database, the auth endpoints answer `503`; the rest of the API keeps working.

## Project structure

```
Semantic-Hub/
│
├── .github/
│   └── workflows/
│       └── tests.yml               # runs the tests on every push (GitHub Actions)
│
├── app/
│   ├── api/
│   │   └── routes/
│   │       ├── auth.py             # login, logout and current user
│   │       ├── overlaps.py         # overlap report over all sources or for one source
│   │       ├── semantic.py         # REST endpoints (resolve, suggest)
│   │       ├── settings.py         # read and change settings
│   │       └── sources.py          # source catalog, admin actions and seed sources
│   ├── auth/
│   │   ├── accounts.py             # user accounts, Argon2 password hashes
│   │   ├── dependencies.py         # session, admin and CSRF checks (FastAPI dependencies)
│   │   ├── models.py               # tables users, sessions and settings
│   │   ├── rate_limit.py           # login rate limit per name and address (in memory)
│   │   ├── runtime.py              # auth services at application start
│   │   ├── sessions.py             # sessions with hashed session and CSRF tokens
│   │   └── settings.py             # admin settings (switch for user proposals)
│   │
│   ├── catalog/
│   │   ├── migrations/             # Alembic migrations, run from code
│   │   ├── db.py                   # database setup, upgrade and downgrade
│   │   ├── downloads.json          # shipped download table: namespace → file location (currently schema.org)
│   │   ├── downloads.py            # download table: load, look up file locations for a namespace
│   │   ├── models.py               # tables sources and source_loads, status transitions
│   │   ├── repository.py           # source catalog with prefix conflict check and load records
│   │   ├── runtime.py              # catalog and worker at application start
│   │   ├── seed.json               # shipped seed sources (QUDT, DPPO, VEC, KBL, SI)
│   │   ├── seed.py                 # seed list: load, activate, preselect
│   │   └── worker.py               # background loading of catalog sources into the registry
│   │
│   ├── fetch/
│   │   ├── cache.py                # file cache for raw source data (latest state per source and location)
│   │   └── safe_fetcher.py         # safe fetching of external content (address checks, limits)
│   │
│   │
│   ├── formatter/
│   │   ├── base.py                 # common formatter interface
│   │   ├── original.py             # source-oriented output
│   │   ├── iec61360.py             # IEC 61360-oriented output
│   │   └── iec61360_types.py       # data type mapping for IEC 61360 output
│   │
│   ├── models/
│   │   └── semantic.py             # internal semantic model
│   │
│   ├── registry/
│   │   ├── overlaps.py             # overlap report: confirmed, external, candidates
│   │   └── registry.py             # registration of semantic sources at runtime (copy-on-write)
│   │
│   ├── resolver/
│   │   └── resolver.py             # resolution of semantic identifiers
│   │
│   ├── sources/
│   │   ├── base.py                 # common semantic source interface
│   │   ├── mock.py                 # mock source (development / testing)
│   │   ├── provenance.py           # wrapper adding license, locations and load time to catalog sources
│   │   ├── ranking.py              # ranking of suggestions (exact, prefix, substring)
│   │   ├── unavailable.py          # placeholder answering 503 for catalog sources that are not loaded
│   │   └── generic/                # source types defined by configuration only
│   │       ├── analyzer.py         # suggests configurations and samples entries for the source preview
│   │       ├── config_schema.py    # configuration schemas of the RDF, XSD and table source types (Pydantic)
│   │       ├── context.py          # reads JSON-LD contexts for the context analysis
│   │       ├── factory.py          # builds a source from a catalog entry
│   │       ├── formats.py          # detects formats from file extensions and content types
│   │       ├── rdf.py              # generic RDF source type
│   │       ├── table.py            # generic table source type (CSV, xlsx via openpyxl)
│   │       └── xsd.py              # generic XSD source type (parsed with defusedxml)
│   │
│   ├── static/
│   │   ├── swagger/                # local copy of Swagger UI (swagger-ui-dist 5.17.14, Apache License 2.0)
│   │   └── ui/                     # demo page, served under /ui/
│   │       ├── index.html          # page structure
│   │       ├── i18n.js             # texts per language (de, en)
│   │       ├── ui.css              # colour and font tokens, light and dark theme
│   │       └── ui.js               # suggestions, resolution, property table, language switch
│   │
│   ├── cli.py                      # command line for user accounts
│   ├── config.py                   # configuration via environment variables (source and database URLs, cache folder, cookie flag)
│   └── main.py                     # FastAPI application, demo page and local Swagger UI
│
├── scripts/
│   └── start-demo.ps1              # demo start, waits for the seed sources
│
├── docs/                           # documentation (architecture, sources, API, development, decisions in adr/)
├── tests/                          # pytest test suite
├── LICENSE                         # Apache License 2.0
├── requirements-dev.txt
├── requirements.txt
└── README.md
```

The structure is intentionally modular so that semantic sources and formatting logic can be developed independently from the REST API.
