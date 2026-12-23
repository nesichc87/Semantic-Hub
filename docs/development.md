[← Back to README](../README.md)

# Development

Developed and tested with Python 3.13.

Install the Python dependencies, including the test tools:

```
pip install -r requirements-dev.txt
```

Start the development server:

```
uvicorn app.main:app --reload
```

The API will then be available at `http://127.0.0.1:8000`, Swagger UI at `http://127.0.0.1:8000/docs` and the demo page at `http://127.0.0.1:8000/ui/`.

Run the tests:

```
python -m pytest
```

The tests also run automatically on every push and pull request (GitHub Actions, `.github/workflows/tests.yml`).

Note: Seed sources such as the QUDT units, the DPPO modules, the VEC ontology or the KBL schema are loaded from their location (e.g. qudt.org, liusemweb.github.io, ecad-wiki.prostep.org) once they are active in the catalog. Resolving these identifiers therefore requires network access at least once; afterwards they are read from the file cache. The seed sources are checked with real data only when `SEMANTIC_HUB_TEST_SOURCES_DIR` points to a folder with `qudt-unit.ttl`, the five DPPO modules (`dpp-odp.ttl`, `dpp-core.ttl`, `dpp-info.ttl`, `dpp-comp.ttl`, `dpp-prov.ttl`), `vec-2.2.0-ontology.ttl`, `kbl2.5-sr1.xsd` or `si-units.ttl`; otherwise these tests are skipped.

After one start with network access, active sources are read from the file cache, so later starts also work offline (see [Running the demo offline](#running-the-demo-offline)).

## Source catalog database

The source catalog (configuration, status and load results of the generic sources) is stored in a database. At start, the application brings the database to the latest migration and activates preselected seed sources; `/health` reports whether the database is reachable. If the database is not reachable, the application still starts. If `SEMANTIC_HUB_DATABASE_START_TIMEOUT` is set, the application first retries opening the database every 2 seconds for up to that many seconds; meanwhile the API does not answer yet. A value that is not a number of at least 0 stops the start. Without `SEMANTIC_HUB_DATABASE_URL`, a local start (e.g. `uvicorn app.main:app --reload`) creates `semantic-hub.db` in the working directory.

| Variable | Default |
|---|---|
| `SEMANTIC_HUB_DATABASE_URL` | `sqlite:///semantic-hub.db` (SQLite file in the working directory) |
| `SEMANTIC_HUB_DATABASE_START_TIMEOUT` | `0` (a single attempt; `60` in the Docker image) |
| `SEMANTIC_HUB_CACHE_DIR` | `cache` (folder in the working directory; `/data/cache` in the Docker image) |

At start, a background worker loads all approved and active catalog sources: from the file cache if present, otherwise from the network. Until a source is loaded, its terms are answered with 503.
If the variable is not set or empty, the default is used. The database file is not part of the repository (`*.db` is ignored). With Docker Compose, the application uses the PostgreSQL container (see [Deployment](#deployment)).

Migrations are part of the application (`app/catalog/migrations`) and are run from code, so no `alembic.ini` is needed.

| Variable | Meaning |
|---|---|
| `SEMANTIC_HUB_SEED_SOURCES` | Comma-separated IDs of shipped seed sources to activate at the first start, meant for installations without the frontend (only if the catalog is empty; leave it unset to activate sources on the page "Seed sources"). Setting it confirms the licenses of these sources. The shipped seed list offers `qudt`, `dppo`, `vec`, `kbl` and `si`. |

## User accounts

Logging in needs a user account in the catalog database. Accounts are managed on the command line; passwords are asked interactively and never passed as arguments:

```
python -m app.cli create-user <name> [--role user|admin]
python -m app.cli set-password <name>
python -m app.cli disable-user <name>
python -m app.cli list-users
```

The command line uses the same `SEMANTIC_HUB_DATABASE_URL` as the application and brings the database to the latest migration first. Names have 3 to 50 characters from `a-z`, `0-9`, `.`, `_` and `-`; passwords have at least 12 characters. The default role is `user`.

| Variable | Default |
|---|---|
| `SEMANTIC_HUB_COOKIE_SECURE` | off; `true`, `1` or `yes` switch it on, `false`, `0` or `no` switch it off, any other value stops the start |

Switch `SEMANTIC_HUB_COOKIE_SECURE` on when the hub is served over HTTPS; browsers then send the login cookies only over HTTPS. Without the catalog database, the login endpoints answer 503.

Admins can always add sources. Users may propose sources only after an admin switched this on with `PATCH /api/settings` and `{"user_proposals_enabled": true}` (see [REST API](api.md#settings)).

## Frontend

The web application for managing sources is built with React, TypeScript and Vite and lives in the folder `frontend/`. It is optional: the API, Swagger UI and the demo page work without it. Developing it requires Node.js 20.19+ or 22.12+ (developed with Node.js 24). Formulas in descriptions are shown with KaTeX (MIT License), whose code and fonts are part of the build.

In the folder `frontend/`:

- `npm install` installs the dependencies from `package-lock.json`.
- `npm run dev` starts the development server with live reload at `http://localhost:5173/`. It forwards requests to `/api` to the API at `http://127.0.0.1:8000`, so start the API first (`uvicorn app.main:app --reload`).
- `npm test` runs the tests (Vitest with jsdom).
- `npm run lint` checks the code (Oxlint).
- `npm run build` checks the types and builds the application into `frontend/dist/`.

The application has a navigation bar and these pages:

- The start page (`/`), also reached with "Search" in the navigation and with the title: a semantic ID is resolved exactly ("Resolve" or Enter) and shown in the formats `original` and `iec61360` side by side, with a table of the properties comparing their data types in the source and in IEC 61360; a click on the ID of a property resolves it. Equivalents (`equivalents`, `is_case_of`) are listed one per line (`[]` if there are none), unit values as `unit.symbol`, `unit.quantity_kind` and so on (`unit` is `null` for terms that are not units). Formulas in descriptions (`$…$` inline, `$$…$$` as a display formula, as QUDT writes them) are shown with KaTeX, which is loaded only for a description with a `$`; an invalid formula stays visible as marked source text. A `$` used for something else, e.g. a price, would be read as a formula as well; in the shipped sources, VEC, KBL and DPPO contain no `$`, and the QUDT examples checked in December 2026 were all formulas. For an unknown ID, the page says that no term has it and offers an ID that differs only in letter case, if there is one (searched with `/api/suggest`); other failures show the message of the API. While typing, from two characters on and 250 ms after the last keystroke, the page lists matching IDs from `/api/suggest` in one list, ranked across sources as the API returns them; the first ten are shown, the others only counted, and the page says when no ID matches. The arrow keys mark a suggestion and Enter resolves it; a click resolves it as well. Escape or a click outside closes the list and keeps the typed text. The field follows the ARIA combobox pattern and keeps the focus.
- A login page (`/login`) for the accounts created with the CLI (see [User accounts](#user-accounts)).
- A list of the catalog sources (`/sources`), whose content depends on who is logged in (see [API](api.md#source-catalog)). When the catalog is empty, it points admins to the seed sources.
- A details page for each source (`/sources/:id`), linked from the source ID in the list. It shows type, prefixes, status, license, creation and update time and the configuration, the status reason and the proposer only when the API sends them, and for admins the latest load attempts; unknown and hidden sources both show "Source not found.". Admins can approve a `proposed` or `disabled` source there (the license is required and prefilled with the stored one), reject a `proposed` source with a reason, reload an `active` or `error` source and disable an `approved`, `active` or `error` source; after each change the page loads the source again. A `disabled` or `rejected` source can be deleted after a question; the page then links back to the list.
- A page to propose a source (`/sources/new`), open to admins and, while user proposals are switched on, to all logged-in users (it reads `GET /api/settings`). It shows the preview of a location (see [Preview](api.md#preview)) with an overview, the first examples, warnings and the suggested catalog entry. For a table, the sheet, the header row, the delimiter (csv) and the column mapping can be changed and checked again; the columns of the file are listed with example values, and after a change of sheet, header row or delimiter the mapping is suggested again. For a complete entry, the overlaps with the registered sources can be checked (`POST /api/overlaps`; the first 20 candidates are listed, the others only counted), a license can be entered (licenses named in the file are shown as a hint, never taken over) and the entry is proposed with `POST /api/sources`; it is stored as `proposed` and loaded only after an admin approved it. Admins see the option "Approve and load now", checked by default: then a license is required, and the source is stored as `approved` and queued for loading at once. While a table is checked again, nothing can be checked or proposed. A location and format in the address (`/sources/new?location=…&format=…`) fill the form and start the preview when the page opens; an unknown format is ignored.
- A page with the sources of a JSON-LD context (`/sources/context`, "From context" in the navigation), open to the same users as the page to propose a source. It lists the namespaces of a context (see [Context analysis](api.md#context-analysis)) with prefix, references and the sources that already cover them. "Preview" opens the page to propose a source with the file from the download table, else with the namespace itself; a namespace covered by a catalog or seed source has no link. The analysed context stays in the address (`?location=…`), so that "back" from the preview shows the list again (after a new analysis).
- For admins, a page with the seed sources (`/seed-sources`), where each one is activated after accepting its license (see [API](api.md#seed-sources)).
- For admins, the overlap report of all registered sources (`/overlaps`, see [API](api.md#overlap-report)), loaded when the page opens and checked again on request; the last report stays visible while it is checked again. Pairs are shown as the API returns them; the first 20 candidates are listed, the others only counted. The report can be narrowed to one source that occurs in its pairs: this happens in the browser without a new request, puts the concept of the chosen source first and applies the limit of 20 candidates after filtering. External namespaces are counted over all sources, so they are shown only without a chosen source.
- For admins, the settings (`/settings`, see [API](api.md#settings)): whether users may propose sources. "Save" is enabled only when something has changed; the page then shows the settings stored by the API.

The application calls the API only through `src/api.ts`, which sends the CSRF token with changing requests; failure messages are built in `src/failures.ts` and show the message of the API, for validation errors as "field: message". Styles in `src/index.css` mostly use element selectors; classes are used only where needed (`code` for identifiers, `wide`, `overview`, `sources` for the list of sources, and on the search page `views`, `null` for missing values, `link` for buttons that look like links and `suggestions` for the list of suggestions). The tests replace `fetch` with `vi.stubGlobal`; shared helpers are in `src/test-utils.ts`. The tests run in English, because jsdom reports the browser language `en-US`.

The interface is available in German and English. The switch in the header ("DE", "EN") changes the language at once and remembers it in the browser (`localStorage`, key `semantic-hub-language`, as on the demo page); without a stored choice, a German browser gets German and any other browser English. The texts are kept in `src/texts.ts`, one object per language; the build fails if a key is missing in German. Messages of the API and the data of the sources are shown as they come.

## Running the demo offline

`scripts/start-demo.ps1` (Windows PowerShell) starts the application for a demo and opens the demo page. The sources come from the catalog: the seed sources must be active there, and after one start with network access they are read from the file cache, so later starts also work without network. The script uses the same catalog database and file cache as a local start (by default `semantic-hub.db` and `cache` in the repository folder, see [Source catalog database](#source-catalog-database)). It

1. refuses to start if a server is already running on the port,
2. starts uvicorn in a separate window, using the Python interpreter from `.venv`,
3. waits until `/health` responds,
4. resolves one identifier per shipped seed source (`kbl:Component`, `vec:PartVersion`, `qudt:unit:M`, `dppo:dpp-core:ComponentDPP`) and waits until each one is loaded,
5. opens the demo page in the browser.

If a seed source is not active, or not loaded within the time limit (e.g. no network at the first start), the script stops the server, explains what to do and ends with exit code 1. For a new, empty catalog, set `SEMANTIC_HUB_SEED_SOURCES` before the start, e.g. `$env:SEMANTIC_HUB_SEED_SOURCES = 'kbl,vec,qudt,dppo'`; this confirms their licenses (see [Sources](sources.md)). In a catalog already in use, an admin activates them on the page "Seed sources" of the web application.

```
powershell -ExecutionPolicy Bypass -File .\scripts\start-demo.ps1
```

`-Port` selects a different port (default: 8000), `-LoadTimeoutSec` the time limit for loading all seed sources in seconds (default: 120). `-ExecutionPolicy Bypass` applies to this call only and is needed if running scripts is disabled on the machine.

## Deployment

The Semantic Hub runs as two Docker containers: `semantic-hub` with the FastAPI application (resolver, registry, catalog sources, demo page) and `db` with PostgreSQL for the source catalog. A third container, `frontend`, is optional: nginx serves the web application and forwards `/api` to `semantic-hub`; it is only started with the Compose profile `frontend`. The images only package the state of the checked-out tag; they contain no source data.

```
┌──────────────────────────┐      ┌──────────────────────────────┐      ┌──────────────────────┐
│ frontend (port 8080)     │      │ semantic-hub (port 8000)     │      │ db                   │
│  nginx, web application  │ ───► │  FastAPI, Resolver/Registry  │ ───► │  PostgreSQL 18       │
│  /api/ → semantic-hub    │      │  Semantic Sources            │      │  source catalog      │
│  optional (profile)      │      │  /ui/, /docs, /health        │      │  volume db-data      │
└──────────────────────────┘      └──────────────────────────────┘      └──────────────────────┘
```

Requirements: Docker with Docker Compose v2, and network access to the servers of the active sources (e.g. prostep ECAD wiki, qudt.org, liusemweb.github.io) when a source is loaded for the first time (see [Offline use](#offline-use)).

### Start

```
git clone --branch <tag> https://github.com/nesichc87/Semantic-Hub.git
cd Semantic-Hub
cp .env.example .env      # PowerShell: Copy-Item .env.example .env
# set POSTGRES_PASSWORD in .env
docker compose up -d --build
```
Without `POSTGRES_PASSWORD` in `.env`, `docker compose` stops with a message. The database port is not published; only the application reaches it. Releases up to `v0.1.1` run without a database; for those, follow the documentation in the respective tag.

The API listens on port 8000 (change it with the environment variable `SEMANTIC_HUB_PORT`, e.g. `SEMANTIC_HUB_PORT=8080`).

To start the optional web application as well, add the Compose profile: `docker compose --profile frontend up -d --build`. It is then available at `http://localhost:8080/`; change the port with `SEMANTIC_HUB_FRONTEND_PORT` (it must differ from `SEMANTIC_HUB_PORT`).

Behind the frontend, the application takes the client address (used by the login rate limit) from the `X-Forwarded-For` header, but only for requests from the frontend container: `FORWARDED_ALLOW_IPS` in `docker-compose.yml` trusts its fixed address `172.28.0.10` in the subnet `172.28.0.0/24`. Direct requests on port 8000 cannot fake the header. If this subnet collides with another network on the Docker host, change the subnet, the frontend address and `FORWARDED_ALLOW_IPS` together.

### Check

```
docker compose ps
curl http://localhost:8000/health
curl "http://localhost:8000/api/resolve/kbl:Component"
```

- `docker compose ps` shows the state `healthy` once the health check on `/health` succeeds.
- `/health` returns `{"status": "ok", "database": "ok"}`. If the catalog database cannot be reached, it returns 503 with `{"status": "degraded", "database": "unavailable"}`, and the container is reported as `unhealthy`; the demo page keeps working, but no catalog source is available.
- The demo page is at `http://localhost:8000/ui/`, Swagger UI at `http://localhost:8000/docs`.
- With the profile `frontend`, `docker compose --profile frontend ps` also lists `frontend`. `http://localhost:8080/` shows the web application, and `http://localhost:8080/api/resolve/kbl:Component` reaches the API through nginx.
- At start, the application loads the active sources in the background; until a source is loaded, its identifiers return 503. A source that cannot be loaded returns 503 and does not affect the others.

### User accounts

Create the first admin account in the running container:

```
docker compose exec semantic-hub python -m app.cli create-user <name> --role admin
```

The other commands work the same way (see [User accounts](#user-accounts)).

### Offline use

Active sources keep their raw data in the volume `cache-data`. After one start with network access, a restart loads them from there, so the containers also run without network. `docker compose down -v` deletes the cache together with the catalog; the next start then needs network access again.

### Logs, restart, stop

```
docker compose logs -f
docker compose restart
docker compose down
```

All containers restart automatically after a reboot of the Docker host (`restart: unless-stopped`). With the web application, add `--profile frontend` to these commands and to the update commands below; without it, `docker compose down` leaves the `frontend` container running. Sources are loaded again after every restart, from the volume `cache-data` if their raw data is there. The source catalog is kept in the volume `db-data`, the raw data of catalog sources in the volume `cache-data`; `docker compose down -v` deletes both.

### Update

```
git fetch --tags
git checkout <new tag>
docker compose up -d --build
```

When updating from `v0.1.1` (no database) to a release with database, create `.env` from `.env.example` first.

The Compose network has a fixed subnet since the frontend container was added. When updating an installation that is already running, stop it first with `docker compose --profile frontend down` and then start it again; otherwise Compose recreates the network while the containers start, and the application may not reach the database until it is restarted.

## Branches and releases

- `main` contains the latest presentable state. It is only changed via pull requests from `develop`, and the tests must pass.
- `develop` is the integration branch for ongoing work.
- Work is done in feature branches created from `develop` (e.g. `feature/generic-sources`) and merged back into `develop` via pull request once the tests pass.
- Presentable states are tagged on `main` using semantic versioning (`vMAJOR.MINOR.PATCH`).

| Tag | State |
|---|---|
| `v0.1.0` | State presented at the AAS-Anwendertreffen 2026 |
| `v0.1.1` | Docker packaging of `v0.1.0` |
| `v0.2.0` | Source catalog with configurable sources, web frontend, user accounts and overlap report |

To run a tagged state, check out the tag, e.g. `git checkout v0.1.0`.
