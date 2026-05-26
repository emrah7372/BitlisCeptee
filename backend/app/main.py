from __future__ import annotations

from contextlib import asynccontextmanager

import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings

# ---------------------------------------------------------------------------
# Logging must be set up before any other import that might emit log records.
# ---------------------------------------------------------------------------
from app.core.logging import setup_logging

setup_logging()

from app.core.logging import get_logger  # noqa: E402  (after setup)

logger = get_logger("bitliscepte.app")

# Import all models so Alembic (and SQLAlchemy) can detect them at startup.
import app.models  # noqa: F401

from app.api.health import router as health_router
from app.api.v1 import api_v1_router
from app.api.exception_handlers import (
    app_error_handler,
    http_exception_handler,
    request_validation_handler,
    response_validation_handler,
    unhandled_exception_handler,
)
from app.core.errors import AppError
from app.middleware import (
    RequestLoggingMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
)


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(application: FastAPI):  # type: ignore[type-arg]
    """Application lifespan: startup and shutdown logic."""
    logger.info(
        "startup_begin",
        extra={
            "environment": settings.environment,
            "rate_limit_login": f"{settings.rate_limit_login_max}/{settings.rate_limit_login_window}s",
            "rate_limit_register": f"{settings.rate_limit_register_max}/{settings.rate_limit_register_window}s",
            "login_lockout": f"{settings.login_max_failures} fails -> {settings.login_lockout_seconds}s",
            "max_body_kb": settings.max_request_body_bytes // 1024,
        },
    )

    from app.database import AsyncSessionLocal
    from app.services.line_service import ensure_line_types_seeded

    async with AsyncSessionLocal() as seed_db:
        await ensure_line_types_seeded(seed_db)

    logger.info("startup_complete")

    yield

    logger.info("shutdown_begin")
    from app.redis_client import redis_client
    await redis_client.aclose()
    logger.info("shutdown_complete")


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Bitlis Cepte API",
    version="0.1.0",
    lifespan=lifespan,
    # Disable FastAPI's built-in exception handlers so ours take full control.
    docs_url="/docs",
    redoc_url="/redoc",
)

# ---------------------------------------------------------------------------
# Exception handlers  (registered before middleware so they always fire)
# ---------------------------------------------------------------------------

app.add_exception_handler(StarletteHTTPException, http_exception_handler)          # type: ignore[arg-type]
app.add_exception_handler(RequestValidationError, request_validation_handler)      # type: ignore[arg-type]
app.add_exception_handler(ResponseValidationError, response_validation_handler)    # type: ignore[arg-type]
app.add_exception_handler(AppError, app_error_handler)                             # type: ignore[arg-type]
app.add_exception_handler(Exception, unhandled_exception_handler)

# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

if settings.environment == "development":
    allow_origins = ["*"]
else:
    allow_origins = []  # Configure explicitly per environment in production.

# Middleware stack — add_middleware is LIFO: last registered = outermost.
# Request traversal order: RequestLogging → RequestSizeLimit → SecurityHeaders → CORS → routes
# Response traversal order: routes → CORS → SecurityHeaders → RequestSizeLimit → RequestLogging

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(SecurityHeadersMiddleware)

app.add_middleware(
    RequestSizeLimitMiddleware,
    max_bytes=settings.max_request_body_bytes,
    # Multipart uploads for admin-only media legitimately exceed the tiny
    # JSON limit. Keep the allowlist narrow to minimise the surface area.
    upload_paths=("/api/v1/admin/uploads/",),
    upload_max_bytes=settings.upload_max_bytes,
)

app.add_middleware(RequestLoggingMiddleware)   # outermost — assigns request_id, times everything

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(api_v1_router)
app.include_router(health_router)

# ---------------------------------------------------------------------------
# Static /media — user-uploaded assets (announcement covers, etc.)
# ---------------------------------------------------------------------------
#
# `/media` is served read-only by FastAPI's StaticFiles. Uploads land on
# disk via the admin upload endpoints; this mount just exposes them. Making
# the directory at startup is a no-op if it already exists, so deployments
# don't need to pre-create it.
os.makedirs(settings.media_dir, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")

# ---------------------------------------------------------------------------
# Admin panel SPA — served from /admin (built via `npm run build` in /admin)
# ---------------------------------------------------------------------------
_ADMIN_DIST = "/admin_dist" if os.path.isdir("/admin_dist") else os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "admin", "dist")
)

if os.path.isdir(_ADMIN_DIST):
    app.mount("/admin/assets", StaticFiles(directory=os.path.join(_ADMIN_DIST, "assets")), name="admin-assets")

    @app.get("/admin/{full_path:path}", include_in_schema=False)
    async def serve_admin_spa(full_path: str) -> FileResponse:
        return FileResponse(os.path.join(_ADMIN_DIST, "index.html"))

    @app.get("/admin", include_in_schema=False)
    async def serve_admin_root() -> FileResponse:
        return FileResponse(os.path.join(_ADMIN_DIST, "index.html"))

    @app.get("/", include_in_schema=False)
    async def redirect_root() -> RedirectResponse:
        return RedirectResponse(url="/admin")

    @app.get("/login", include_in_schema=False)
    async def redirect_login() -> RedirectResponse:
        return RedirectResponse(url="/admin/login")
