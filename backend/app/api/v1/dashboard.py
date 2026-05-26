from __future__ import annotations

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.database import get_db
from app.models.user import User
from app.redis_client import get_redis
from app.schemas.dashboard import (
    DashboardBreakdown,
    DashboardOperations,
    DashboardRecentActivity,
    DashboardSummary,
)
from app.services.dashboard_service import (
    get_breakdown,
    get_operations,
    get_recent_activity,
    get_summary,
    invalidate_dashboard_cache,
)

router = APIRouter(prefix="/admin/dashboard", tags=["Admin — Dashboard"])


# ---------------------------------------------------------------------------
# Summary cards  — React KPI strip
# ---------------------------------------------------------------------------


@router.get(
    "/summary",
    response_model=DashboardSummary,
    summary="[Admin] Dashboard summary cards (KPIs)",
)
async def dashboard_summary(
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> DashboardSummary:
    """
    Returns system-wide counters for the admin dashboard KPI strip.
    Cached in Redis for 60 seconds.

    Includes: users, lines, stops, schedules, vehicles, trips,
    announcements, and push token counts.
    """
    return await get_summary(db, redis)


# ---------------------------------------------------------------------------
# Breakdown analytics  — React charts
# ---------------------------------------------------------------------------


@router.get(
    "/breakdown",
    response_model=DashboardBreakdown,
    summary="[Admin] Grouped analytics breakdown (charts)",
)
async def dashboard_breakdown(
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> DashboardBreakdown:
    """
    Returns grouped aggregate counts suitable for bar/pie charts.
    Cached in Redis for 120 seconds.

    Includes:
    - Lines by type (city / inter_district)
    - Schedules by day_type (weekday / saturday / sunday / all)
    - Vehicles by status (active / inactive)
    - Announcements by type (general / disruption / info)
    - Announcements by status (published / draft / expired)
    - Users by role (admin / user)
    """
    return await get_breakdown(db, redis)


# ---------------------------------------------------------------------------
# Operational overview  — React ops table
# ---------------------------------------------------------------------------


@router.get(
    "/operations",
    response_model=DashboardOperations,
    summary="[Admin] Real-time operational overview",
)
async def dashboard_operations(
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> DashboardOperations:
    """
    Returns current operational state for the admin ops panel.
    Cached in Redis for 30 seconds (most real-time of all dashboard endpoints).

    Includes:
    - Currently active trips (vehicle plate, line, direction, start time)
    - Inactive vehicles
    - Active lines with no running vehicle
    - Draft (unpublished) announcements
    - Expired published announcements
    """
    return await get_operations(db, redis)


# ---------------------------------------------------------------------------
# Recent activity  — React activity feed
# ---------------------------------------------------------------------------


@router.get(
    "/recent",
    response_model=DashboardRecentActivity,
    summary="[Admin] Recent activity feed",
)
async def dashboard_recent(
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> DashboardRecentActivity:
    """
    Returns the 10 most recent records in each category.
    Cached in Redis for 60 seconds.

    Includes: recently registered users, updated lines,
    created announcements, and started trips.
    """
    return await get_recent_activity(db, redis)


# ---------------------------------------------------------------------------
# Cache bust  (optional admin utility)
# ---------------------------------------------------------------------------


@router.post(
    "/cache/invalidate",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="[Admin] Manually invalidate all dashboard cache",
)
async def bust_dashboard_cache(
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> None:
    """
    Force-clears all dashboard Redis cache keys.
    Useful after bulk imports or major admin operations.
    Next request to any dashboard endpoint will rebuild from DB.
    """
    await invalidate_dashboard_cache(redis)
