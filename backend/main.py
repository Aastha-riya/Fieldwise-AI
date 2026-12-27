"""
FIELDWISE AI — FastAPI application entry point.

Responsibilities
----------------
* Build and configure the FastAPI app instance.
* Register secure CORS middleware driven by ``CORS_ORIGINS``.
* Attach security response headers middleware.
* Add a global exception handler so stack traces / secrets never leak.
* Run startup checks (Task Pack + DB schema) using FastAPI lifespan.
* Mount all API routers.
* Serve the built React SPA from ``frontend/dist`` when present (for
  single-service production deployment).
"""

from __future__ import annotations

import importlib
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.database import create_all_tables

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan (replaces deprecated @app.on_event)
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    from backend.taskpack.loader import load_task_pack
    from backend.taskpack.validator import TaskPackValidationError

    settings = get_settings()
    try:
        load_task_pack()
    except TaskPackValidationError as exc:
        logger.error("FIELDWISE STARTUP ERROR: %s", exc)
        sys.exit(1)
    except (FileNotFoundError, IsADirectoryError) as exc:
        logger.error("FIELDWISE STARTUP ERROR: Task Pack error: %s", exc)
        sys.exit(1)

    await create_all_tables()
    if not settings.GROQ_API_KEY:
        logger.warning(
            "GROQ_API_KEY is not set — deterministic validation, demo seeding, "
            "and PDF dossiers work normally, while LLM vision/extraction calls "
            "will return graceful fallbacks."
        )
    logger.info(
        "FIELDWISE AI backend started successfully (env=%s, docs=%s).",
        settings.ENV,
        "/api/docs" if settings.ENABLE_DOCS else "disabled",
    )
    yield


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------


def create_app() -> FastAPI:
    """Construct and return the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title="FIELDWISE AI",
        description=(
            "Multimodal agentic field-operations copilot for frontline workers. "
            "Guides workers through prescribed tasks using voice, images, documents, "
            "and checklists, then generates a review-ready PDF dossier."
        ),
        version="0.1.0",
        docs_url="/api/docs" if settings.ENABLE_DOCS else None,
        redoc_url="/api/redoc" if settings.ENABLE_DOCS else None,
        openapi_url="/api/openapi.json" if settings.ENABLE_DOCS else None,
        lifespan=lifespan,
    )

    # ------------------------------------------------------------------ #
    # CORS — explicit allowlist; never combine wildcard "*" with credentials
    # ------------------------------------------------------------------ #
    origins = settings.cors_origins_list
    allow_wildcard = origins == ["*"]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=not allow_wildcard,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "Accept"],
    )

    # ------------------------------------------------------------------ #
    # Security headers middleware
    # ------------------------------------------------------------------ #
    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy", "microphone=(self), camera=(self), geolocation=()"
        )
        if not request.url.path.startswith(("/api/docs", "/api/redoc")):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; "
                "img-src 'self' data: blob:; "
                "style-src 'self' 'unsafe-inline'; "
                "script-src 'self' 'unsafe-inline'; "
                "connect-src 'self'; "
                "font-src 'self' data:; "
                "frame-ancestors 'none';",
            )
        if settings.ENV.lower() == "production":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    # ------------------------------------------------------------------ #
    # Global exception handler — never expose internals or secrets
    # ------------------------------------------------------------------ #
    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    # ------------------------------------------------------------------ #
    # API Routers
    # ------------------------------------------------------------------ #
    _register_routers(application)

    # ------------------------------------------------------------------ #
    # Serve built React SPA when frontend/dist exists
    # ------------------------------------------------------------------ #
    dist_dir = settings.resolved_frontend_dist
    if dist_dir is not None:
        _mount_spa(application, dist_dir)
    else:
        @application.get("/", include_in_schema=False)
        async def root_info():
            return {
                "service": "FIELDWISE AI",
                "status": "ok",
                "docs": "/api/docs" if settings.ENABLE_DOCS else None,
            }

    return application


def _mount_spa(app: FastAPI, dist_dir: Path) -> None:
    """Mount Vite static assets and SPA fallback for client-side routes."""
    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    index_file = dist_dir / "index.html"

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        # Never swallow API routes
        if full_path.startswith("api/") or full_path == "api":
            return JSONResponse(status_code=404, content={"detail": "Not found"})

        # Serve existing root-level static files safely inside dist_dir
        if full_path:
            candidate = (dist_dir / full_path).resolve()
            if dist_dir in candidate.parents and candidate.is_file():
                return FileResponse(str(candidate))

        return FileResponse(str(index_file))


def _register_routers(app: FastAPI) -> None:
    """Mount all API routers onto the application."""
    _safe_include(app, "backend.routers.health", prefix="/api")
    _safe_include(app, "backend.routers.tasks", prefix="/api")
    _safe_include(app, "backend.routers.evidence", prefix="/api")
    _safe_include(app, "backend.routers.observations", prefix="/api")
    _safe_include(app, "backend.routers.validation", prefix="/api")
    _safe_include(app, "backend.routers.agent", prefix="/api")
    _safe_include(app, "backend.routers.dossier", prefix="/api")
    _safe_include(app, "backend.routers.demo", prefix="/api")


def _safe_include(app: FastAPI, module_path: str, prefix: str) -> None:
    """Import *module_path* and include its ``router`` object."""
    try:
        module = importlib.import_module(module_path)
        router = getattr(module, "router", None)
        if router is None:
            logger.warning("Module %s has no 'router' attribute — skipping.", module_path)
            return
        app.include_router(router, prefix=prefix)
        logger.debug("Registered router from %s", module_path)
    except ModuleNotFoundError:
        logger.warning("Router module %s not found.", module_path)
    except Exception as exc:  # pragma: no cover
        logger.error("Failed to load router %s: %s", module_path, exc)


# ---------------------------------------------------------------------------
# Application instance (used by uvicorn)
# ---------------------------------------------------------------------------

app = create_app()

# ---------------------------------------------------------------------------
# Local development entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import os

    uvicorn.run(
        "backend.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("ENV", "development").lower() != "production",
        log_level="info",
    )
