from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import func, or_, select, text

from app.config import settings
from app.core.logging import get_logger

logger = get_logger("bitliscepte.health")

router = APIRouter(tags=["Health"])


# ---------------------------------------------------------------------------
# GET /health  —  liveness probe
# ---------------------------------------------------------------------------

@router.get(
    "/health",
    summary="Liveness probe",
    response_description="Always 200 while the process is running",
)
async def health() -> dict[str, str]:
    """
    Confirms the process is alive and the HTTP server is accepting requests.

    Docker HEALTHCHECK and Kubernetes livenessProbe should point here.
    Never touches the database or Redis — guaranteed sub-millisecond.
    """
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# GET /ready  —  readiness probe
# ---------------------------------------------------------------------------

@router.get(
    "/ready",
    summary="Readiness probe",
    response_description="200 when all dependencies are reachable, 503 otherwise",
)
async def ready() -> JSONResponse:
    """
    Checks that all critical dependencies (PostgreSQL, Redis) are reachable.

    Returns HTTP 200 when the service can serve traffic.
    Returns HTTP 503 when any dependency is unavailable — load balancers and
    Kubernetes readinessProbes should use this to gate traffic.
    """
    from app.database import AsyncSessionLocal
    from app.redis_client import redis_client

    checks: dict[str, str] = {}

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as exc:
        checks["postgres"] = f"error: {exc}"
        logger.warning("readiness_postgres_failed", extra={"error": str(exc)})

    try:
        await redis_client.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"
        logger.warning("readiness_redis_failed", extra={"error": str(exc)})

    is_ready = all(v == "ok" for v in checks.values())
    return JSONResponse(
        status_code=200 if is_ready else 503,
        content={
            "status": "ready" if is_ready else "not_ready",
            "checks": checks,
        },
    )


# ---------------------------------------------------------------------------
# GET /status  —  detailed system status
# ---------------------------------------------------------------------------

@router.get(
    "/status",
    summary="Detailed system status",
    response_description="Dependency health + live row counts + environment info",
)
async def status() -> dict[str, Any]:
    """
    Returns a detailed snapshot useful for monitoring dashboards and debugging.

    Always returns HTTP 200 — degraded state is expressed in the response body
    (unlike /ready which changes the status code so proxies can act on it).

    Runs four lightweight COUNT queries in a single DB round-trip.
    Acceptable latency for a monitoring endpoint; not suitable as a liveness probe.
    """
    from app.database import AsyncSessionLocal
    from app.redis_client import redis_client
    from app.models.announcement import Announcement
    from app.models.line import Line
    from app.models.stop import Stop
    from app.models.vehicle import Vehicle

    db_ok = False
    redis_ok = False
    counts: dict[str, int] = {}
    db_error: str | None = None
    redis_error: str | None = None

    # ── PostgreSQL: single session, four COUNT queries ─────────────────────
    try:
        async with AsyncSessionLocal() as session:
            active_lines = (
                await session.execute(
                    select(func.count())
                    .select_from(Line)
                    .where(Line.deleted_at.is_(None), Line.is_active.is_(True))
                )
            ).scalar_one()

            active_stops = (
                await session.execute(
                    select(func.count())
                    .select_from(Stop)
                    .where(Stop.deleted_at.is_(None), Stop.is_active.is_(True))
                )
            ).scalar_one()

            active_vehicles = (
                await session.execute(
                    select(func.count())
                    .select_from(Vehicle)
                    .where(Vehicle.is_active.is_(True))
                )
            ).scalar_one()

            now = datetime.now(timezone.utc)
            active_announcements = (
                await session.execute(
                    select(func.count())
                    .select_from(Announcement)
                    .where(
                        Announcement.is_published.is_(True),
                        or_(
                            Announcement.expires_at.is_(None),
                            Announcement.expires_at > now,
                        ),
                    )
                )
            ).scalar_one()

        db_ok = True
        counts = {
            "active_lines": active_lines,
            "active_stops": active_stops,
            "active_vehicles": active_vehicles,
            "active_announcements": active_announcements,
        }
    except Exception as exc:
        db_error = str(exc)
        logger.warning("status_db_check_failed", extra={"error": db_error})

    # ── Redis: single PING ──────────────────────────────────────────────────
    try:
        await redis_client.ping()
        redis_ok = True
    except Exception as exc:
        redis_error = str(exc)
        logger.warning("status_redis_check_failed", extra={"error": redis_error})

    # ── Compose response ────────────────────────────────────────────────────
    overall = "ok" if (db_ok and redis_ok) else "degraded"

    deps: dict[str, Any] = {
        "postgres": {"status": "ok"} if db_ok else {"status": "error", "detail": db_error},
        "redis":    {"status": "ok"} if redis_ok else {"status": "error", "detail": redis_error},
    }

    return {
        "status": overall,
        "version": "0.1.0",
        "environment": settings.environment,
        "dependencies": deps,
        "counts": counts,
    }
