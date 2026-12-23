import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth as auth_routes
from app.api.routes import semantic
from app.api.routes import settings as settings_routes
from app.api.routes import sources as source_routes
from app.api.routes import overlaps as overlap_routes
from app.auth.runtime import init_auth
from app.catalog.runtime import check_database, init_catalog, start_worker
from app.config import database_start_timeout
from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.fetch.safe_fetcher import SafeFetcher
from app.catalog.downloads import DEFAULT_DOWNLOADS_PATH, load_downloads


logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"
UI_DIR = STATIC_DIR / "ui"
SWAGGER_DIR = STATIC_DIR / "swagger"

# Swagger UI is served from local copies (swagger-ui-dist 5.17.14) so that
# the API documentation also works without network access.
SWAGGER_JS_URL = "/static/swagger/swagger-ui-bundle.js"
SWAGGER_CSS_URL = "/static/swagger/swagger-ui.css"

DEMO_LINK_BAR = (
    '<div style="padding: 10px 20px; border-bottom: 1px solid #d9d9d9; '
    'font-family: sans-serif; font-size: 15px;">'
    '<a href="/ui/" style="color: #1b46c2; text-decoration: none;">'
    "&larr; Semantic Hub demo page</a></div>"
)

class NoCacheStaticFiles(StaticFiles):
    """
    Static files the browser must revalidate on every load, so that a
    changed demo page is never served from a stale browser cache.
    """

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response

def _load_seeds():
    """Read the seed list; a broken seed file only disables the seed endpoints."""
    try:
        return load_seed(DEFAULT_SEED_PATH)
    except Exception as exc:
        logger.warning("Seed list unavailable: %s", exc, exc_info=True)
        return None

def _load_downloads():
    """Read the download table; a broken file only removes its hits from context analysis."""
    try:
        return load_downloads(DEFAULT_DOWNLOADS_PATH)
    except Exception as exc:
        logger.warning("Download table unavailable: %s", exc, exc_info=True)
        return None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Set up catalog, seed list, preview fetcher, auth and source worker; stop them at shutdown.

    Opening the database is retried for up to SEMANTIC_HUB_DATABASE_START_TIMEOUT
    seconds. A database failure does not stop the application; /health reports it,
    auth endpoints answer 503, and no worker is started. An invalid
    configuration stops the start, and the catalog is closed again.
    """
    state = init_catalog(os.environ, retry_seconds=database_start_timeout(os.environ))
    app.state.catalog = state
    app.state.worker = None
    app.state.seeds = _load_seeds()
    app.state.downloads = _load_downloads()
    app.state.fetcher = SafeFetcher()
    app.state.registry = semantic.registry
    try:
        app.state.auth = init_auth(state, os.environ)
        app.state.worker = start_worker(state, semantic.registry, os.environ)
        yield
    finally:
        # Stop the worker first, so it does not use the database after it is closed.
        if app.state.worker is not None:
            app.state.worker.stop()
        app.state.worker = None
        app.state.auth = None
        app.state.seeds = None
        app.state.downloads = None
        app.state.fetcher = None
        app.state.registry = None
        state.close()
        app.state.catalog = None

app = FastAPI(
    title="Semantic Hub",
    description="""
The Semantic Hub provides a unified retrieval interface for
heterogeneous semantic sources used in Industry 4.0.

It resolves semantic identifiers, suggests matching semantic
concepts and provides different representations of semantic
information while preserving source provenance.
""",
    version="0.2.0",
    docs_url=None,
    lifespan=lifespan,
)


app.include_router(
    semantic.router,
    prefix="/api",
    tags=["Semantic Hub"],
)
app.include_router(auth_routes.router, prefix="/api")
app.include_router(source_routes.router, prefix="/api")
app.include_router(source_routes.seed_router, prefix="/api")
app.include_router(overlap_routes.router, prefix="/api")
app.include_router(settings_routes.router, prefix="/api")

app.mount("/ui", NoCacheStaticFiles(directory=UI_DIR, html=True), name="ui")
app.mount("/static/swagger", StaticFiles(directory=SWAGGER_DIR), name="swagger")


@app.get("/docs", include_in_schema=False)
def swagger_ui() -> HTMLResponse:
    """
    Serve Swagger UI with local assets and a link back to the demo page.
    """

    page = get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        swagger_js_url=SWAGGER_JS_URL,
        swagger_css_url=SWAGGER_CSS_URL,
        swagger_favicon_url="data:,",
    )
    html = page.body.decode("utf-8").replace("<body>", "<body>" + DEMO_LINK_BAR, 1)

    return HTMLResponse(html)


@app.get("/")
def root():
    return {
        "name": "Semantic Hub",
        "version": app.version,
        "status": "running",
    }


@app.get("/health")
def health():
    """Report whether the application and its catalog database are available."""
    state = getattr(app.state, "catalog", None)
    if state is not None and check_database(state):
        return {"status": "ok", "database": "ok"}
    return JSONResponse(
        status_code=503,
        content={"status": "degraded", "database": "unavailable"},
    )
