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

Note: The KBL, VEC and DPPO sources load their source data (KBL XSD, VEC ontology, DPPO modules) from the prostep ECAD wiki and liusemweb.github.io on first use; seed sources such as the QUDT units are loaded from their location (here qudt.org) once they are active in the catalog. Resolving these identifiers therefore requires network access; KBL-related tests may require it as well. The VEC and DPPO tests use small self-written vocabularies and run without network access. The QUDT seed source is checked with real data only when `SEMANTIC_HUB_TEST_SOURCES_DIR` points to a folder with `qudt-unit.ttl`; otherwise these tests are skipped.

To run without network access, local copies of the source data can be configured (see below).

## Configuring source URLs

The source URLs can be overridden with environment variables. If a variable is not set or empty, the default online URL is used.

| Variable | Source | Default |
|---|---|---|
| `SEMANTIC_HUB_KBL_XSD_URL` | KBL XSD | `https://ecad-wiki.prostep.org/specifications/kbl/v25-sr1/kbl2.5-sr1.xsd` |
| `SEMANTIC_HUB_VEC_TTL_URL` | VEC ontology | `https://ecad-wiki.prostep.org/specifications/vec/v220/vec-2.2.0-ontology.ttl` |
| `SEMANTIC_HUB_DPPO_TTL_URL` | DPPO modules | `https://liusemweb.github.io/DPPO/ontology/{module}/0.1/{module}.ttl` |

The variables are read when the application starts, so they must be set before the server is started. Local copies can be configured as `file://` URLs, e.g. in PowerShell:

```
$env:SEMANTIC_HUB_VEC_TTL_URL = "file:///C:/sources/vec-2.2.0-ontology.ttl"
uvicorn app.main:app
```

The DPPO URL is a template: `{module}` is replaced by each module name. A local copy can therefore be configured as e.g. `file:///C:/sources/dppo/{module}.ttl`.

A local copy must have the same format as the online source (XSD for KBL, Turtle for VEC and DPPO). Local copies of source data are not part of this repository; the licenses of the respective sources apply (see [Semantic sources](sources.md)).

## Source catalog database (in development)

The source catalog (configuration, status and load results of the generic sources) is stored in a database. At start, the application brings the database to the latest migration and activates preselected seed sources; `/health` reports whether the database is reachable. If the database is not reachable, the application still starts. Without `SEMANTIC_HUB_DATABASE_URL`, a local start (e.g. `uvicorn app.main:app --reload`) creates `semantic-hub.db` in the working directory.

| Variable | Default |
|---|---|
| `SEMANTIC_HUB_DATABASE_URL` | `sqlite:///semantic-hub.db` (SQLite file in the working directory) |
| `SEMANTIC_HUB_CACHE_DIR` | `cache` (folder in the working directory; `/data/cache` in the Docker image) |

At start, a background worker loads all approved and active catalog sources: from the file cache if present, otherwise from the network. Until a source is loaded, its terms are answered with 503.
If the variable is not set or empty, the default is used. The database file is not part of the repository (`*.db` is ignored). With Docker Compose, the application uses the PostgreSQL container (see [Deployment](#deployment)).

Migrations are part of the application (`app/catalog/migrations`) and are run from code, so no `alembic.ini` is needed.

| Variable | Meaning |
|---|---|
| `SEMANTIC_HUB_SEED_SOURCES` | Comma-separated IDs of shipped seed sources to activate at the first start (only if the catalog is empty). Setting it confirms the licenses of these sources. The shipped seed list is currently empty. |

## User accounts (in development)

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

Admins can always add sources. Users may propose sources only after an admin switched this on with `PATCH /api/settings` and `{"user_proposals_enabled": true}` (see [REST API](api.md#settings-in-development)).

## Frontend (in development)

The web application for managing sources is built with React, TypeScript and Vite and lives in the folder `frontend/`. It is optional: the API, Swagger UI and the demo page work without it. Developing it requires Node.js 20.19+ or 22.12+ (developed with Node.js 24).

In the folder `frontend/`:

- `npm install` installs the dependencies from `package-lock.json`.
- `npm run dev` starts the development server with live reload at `http://localhost:5173/`. It forwards requests to `/api` to the API at `http://127.0.0.1:8000`, so start the API first (`uvicorn app.main:app --reload`).
- `npm test` runs the tests (Vitest with jsdom).
- `npm run lint` checks the code (Oxlint).
- `npm run build` checks the types and builds the application into `frontend/dist/`.

So far the application has a navigation bar and these pages:

- A login page (`/login`) for the accounts created with the CLI (see [User accounts](#user-accounts-in-development)).
- A list of the catalog sources (`/sources`), whose content depends on who is logged in (see [API](api.md#source-catalog-in-development)). When the catalog is empty, it points admins to the seed sources.
- A details page for each source (`/sources/:id`), linked from the source ID in the list. It shows type, prefixes, status, license, creation and update time and the configuration, the status reason and the proposer only when the API sends them, and for admins the latest load attempts; unknown and hidden sources both show "Source not found.". Admins can approve a `proposed` or `disabled` source there (the license is required and prefilled with the stored one), reject a `proposed` source with a reason, reload an `active` or `error` source and disable an `approved`, `active` or `error` source; after each change the page loads the source again.
- A page to propose a source (`/sources/new`), open to admins and, while user proposals are switched on, to all logged-in users (it reads `GET /api/settings`). It shows the preview of a location (see [Preview](api.md#preview)) with an overview, the first examples, warnings and the suggested catalog entry. For a table, the sheet, the header row, the delimiter (csv) and the column mapping can be changed and checked again; the columns of the file are listed with example values, and after a change of sheet, header row or delimiter the mapping is suggested again. For a complete entry, the overlaps with the registered sources can be checked (`POST /api/overlaps`; the first 20 candidates are listed, the others only counted), a license can be entered (licenses named in the file are shown as a hint, never taken over) and the entry is proposed with `POST /api/sources`; it is stored as `proposed` and loaded only after an admin approved it. Admins see the option "Approve and load now", checked by default: then a license is required, and the source is stored as `approved` and queued for loading at once. While a table is checked again, nothing can be checked or proposed.
- For admins, a page with the seed sources (`/seed-sources`), where each one is activated after accepting its license (see [API](api.md#seed-sources-in-development)).
- For admins, the overlap report of all registered sources (`/overlaps`, see [API](api.md#overlap-report-in-development)), loaded when the page opens and checked again on request; the last report stays visible while it is checked again. Pairs are shown as the API returns them; the first 20 candidates are listed, the others only counted.
- For admins, the settings (`/settings`, see [API](api.md#settings-in-development)): whether users may propose sources. "Save" is enabled only when something has changed; the page then shows the settings stored by the API.

The application calls the API only through `src/api.ts`, which sends the CSRF token with changing requests; failure messages are built in `src/failures.ts` and show the message of the API, for validation errors as "field: message". Styles in `src/index.css` mostly use element selectors; classes are used only where needed (`code` for identifiers, `wide`, `overview`). The tests replace `fetch` with `vi.stubGlobal`; shared helpers are in `src/test-utils.ts`. The interface texts are in English for now.

## Running the demo offline

`scripts/start-demo.ps1` (Windows PowerShell) starts the application with local copies of the built-in sources KBL, VEC and DPPO and loads them before the first request, so that the first visitor does not have to wait for the source data to be parsed.

The script expects a folder containing `kbl2.5-sr1.xsd`, `vec-2.2.0-ontology.ttl` and the five DPPO modules (`dpp-odp.ttl`, `dpp-core.ttl`, `dpp-info.ttl`, `dpp-comp.ttl`, `dpp-prov.ttl`). QUDT is a seed source now and is not loaded by the script yet; it is available only while it is active in the catalog and, like every catalog source, is fetched from qudt.org or read from the file cache. It

1. checks that the source files exist and sets the source URL variables to the corresponding `file://` URLs (for DPPO, a URL template),
2. refuses to start if a server is already running on the port,
3. starts uvicorn in a separate window, using the Python interpreter from `.venv`,
4. waits until `/health` responds and resolves one identifier per source,
5. opens the demo page in the browser.

```
powershell -ExecutionPolicy Bypass -File .\scripts\start-demo.ps1 -SourceDir <folder with local copies>
```

`-Port` selects a different port (default: 8000). `-ExecutionPolicy Bypass` applies to this call only and is needed if running scripts is disabled on the machine.

## Deployment

The Semantic Hub runs as two Docker containers: `semantic-hub` with the FastAPI application (resolver, registry, the four built-in sources, demo page) and `db` with PostgreSQL for the source catalog. A third container, `frontend`, is optional: nginx serves the web application and forwards `/api` to `semantic-hub`; it is only started with the Compose profile `frontend`. The images only package the state of the checked-out tag; they contain no source data.

```
┌──────────────────────────┐      ┌──────────────────────────────┐      ┌──────────────────────┐
│ frontend (port 8080)     │      │ semantic-hub (port 8000)     │      │ db                   │
│  nginx, web application  │ ───► │  FastAPI, Resolver/Registry  │ ───► │  PostgreSQL 18       │
│  /api/ → semantic-hub    │      │  Semantic Sources            │      │  source catalog      │
│  optional (profile)      │      │  /ui/, /docs, /health        │      │  volume db-data      │
└──────────────────────────┘      └──────────────────────────────┘      └──────────────────────┘
```

Requirements: Docker with Docker Compose v2, and network access to the source servers (prostep ECAD wiki, qudt.org, liusemweb.github.io) unless local copies are configured (see below).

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
curl "http://localhost:8000/api/resolve/vec:PartVersion"
```

- `docker compose ps` shows the state `healthy` once the health check on `/health` succeeds.
- `/health` returns `{"status": "ok", "database": "ok"}`. If the catalog database cannot be reached, it returns 503 with `{"status": "degraded", "database": "unavailable"}`, and the container is reported as `unhealthy`; the demo page and the built-in sources keep working.
- The demo page is at `http://localhost:8000/ui/`, Swagger UI at `http://localhost:8000/docs`.
- With the profile `frontend`, `docker compose --profile frontend ps` also lists `frontend`. `http://localhost:8080/` shows the web application, and `http://localhost:8080/api/resolve/vec:PartVersion` reaches the API through nginx.
- The sources load their data on first use, so the first request per source takes longer. A source that cannot be loaded returns 503 and does not affect the others.

### User accounts

Create the first admin account in the running container:

```
docker compose exec semantic-hub python -m app.cli create-user <name> --role admin
```

The other commands work the same way (see [User accounts](#user-accounts-in-development)).

### Source URLs and local copies

The source URLs are passed to the container through the environment variables described in "Configuring source URLs". If they are not set, the default online URLs are used. They can be set in the shell or in a `.env` file next to `docker-compose.yml`.

For use without internet access, put the local copies into one folder (same file names as for `scripts/start-demo.ps1`). Build the image once while online, then start with the override file and without `--build`:

```
docker compose build
SEMANTIC_HUB_SOURCE_DIR=/path/to/sources docker compose -f docker-compose.yml -f docker-compose.local-sources.yml up -d
```

In PowerShell:

```
docker compose build
$env:SEMANTIC_HUB_SOURCE_DIR = "C:\sources"
docker compose -f docker-compose.yml -f docker-compose.local-sources.yml up -d
```

Starting with `--build` requires network access even if all image layers are cached, because Docker looks up the base image `python:3.13-slim` in the registry.

The folder is mounted read-only into the container. Local copies of source data are not part of this repository; the licenses of the respective sources apply (see [Semantic sources](sources.md)).

### Logs, restart, stop

```
docker compose logs -f
docker compose restart
docker compose down
```

All containers restart automatically after a reboot of the Docker host (`restart: unless-stopped`). With the web application, add `--profile frontend` to these commands and to the update commands below; without it, `docker compose down` leaves the `frontend` container running. The application keeps no data; sources are loaded again after every restart. The source catalog is kept in the volume `db-data`, the raw data of catalog sources in the volume `cache-data`; `docker compose down -v` deletes both.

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

To run a tagged state, check out the tag, e.g. `git checkout v0.1.0`.
