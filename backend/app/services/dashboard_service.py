from __future__ import annotations

import json
from datetime import datetime, timezone

import redis.asyncio as aioredis
from sqlalchemy import and_, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.enums import TripStatus
from app.models.announcement import Announcement, AnnouncementLine
from app.models.favorite import PushToken
from app.models.line import Line, LineType
from app.models.schedule import Schedule
from app.models.stop import Stop
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleTrip
from app.schemas.dashboard import (
    ActiveTripItem,
    AnnouncementStatusBreakdown,
    CountByLabel,
    DashboardBreakdown,
    DashboardOperations,
    DashboardRecentActivity,
    DashboardSummary,
    DayTypeCount,
    DraftAnnouncementItem,
    ExpiredAnnouncementItem,
    InactiveVehicleItem,
    LineTypeCount,
    LineWithNoVehicleItem,
    RecentAnnouncementItem,
    RecentLineItem,
    RecentTripItem,
    RecentUserItem,
)

# ---------------------------------------------------------------------------
# Redis cache keys + TTLs
# ---------------------------------------------------------------------------

_KEY_SUMMARY    = "dashboard:summary"
_KEY_BREAKDOWN  = "dashboard:breakdown"
_KEY_OPERATIONS = "dashboard:operations"
_KEY_RECENT     = "dashboard:recent"

_TTL_SUMMARY    = 60   # seconds — refreshes fast because active_trips changes
_TTL_BREAKDOWN  = 120  # slower-changing aggregates
_TTL_OPERATIONS = 30   # most real-time panel
_TTL_RECENT     = 60


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Generic Redis cache helpers
# ---------------------------------------------------------------------------


async def _get_cached(redis: aioredis.Redis, key: str):
    raw = await redis.get(key)
    return json.loads(raw) if raw else None


async def _set_cached(redis: aioredis.Redis, key: str, data: dict | list, ttl: int) -> None:
    await redis.set(key, json.dumps(data, default=str), ex=ttl)


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


async def get_summary(db: AsyncSession, redis: aioredis.Redis) -> DashboardSummary:
    cached = await _get_cached(redis, _KEY_SUMMARY)
    if cached:
        return DashboardSummary(**cached)

    now = _now()

    # Run all counts as individual fast queries (each hits a PK/index scan)
    async def _count(q) -> int:
        return (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()

    base_users = select(User).where(User.deleted_at.is_(None))
    total_users       = await _count(base_users)
    active_users      = await _count(base_users.where(User.is_active.is_(True)))

    base_lines = select(Line).where(Line.deleted_at.is_(None))
    total_lines       = await _count(base_lines)
    active_lines      = await _count(base_lines.where(Line.is_active.is_(True)))

    base_stops = select(Stop).where(Stop.deleted_at.is_(None))
    total_stops       = await _count(base_stops)
    active_stops      = await _count(base_stops.where(Stop.is_active.is_(True)))

    base_schedules    = select(Schedule)
    total_schedules   = await _count(base_schedules)
    active_schedules  = await _count(base_schedules.where(Schedule.is_active.is_(True)))

    base_vehicles     = select(Vehicle)
    total_vehicles    = await _count(base_vehicles)
    active_vehicles   = await _count(base_vehicles.where(Vehicle.is_active.is_(True)))

    active_trips      = await _count(
        select(VehicleTrip).where(VehicleTrip.status == TripStatus.active.value)
    )

    base_ann = select(Announcement)
    published_anns    = await _count(base_ann.where(Announcement.is_published.is_(True)))
    active_anns       = await _count(
        base_ann.where(
            Announcement.is_published.is_(True),
            or_(Announcement.published_at.is_(None), Announcement.published_at <= now),
            or_(Announcement.expires_at.is_(None), Announcement.expires_at > now),
        )
    )

    total_push_tokens = await _count(select(PushToken))

    result = DashboardSummary(
        total_users=total_users,
        active_users=active_users,
        total_lines=total_lines,
        active_lines=active_lines,
        total_stops=total_stops,
        active_stops=active_stops,
        total_schedules=total_schedules,
        active_schedules=active_schedules,
        total_vehicles=total_vehicles,
        active_vehicles=active_vehicles,
        active_trips=active_trips,
        published_announcements=published_anns,
        active_announcements=active_anns,
        total_push_tokens=total_push_tokens,
    )

    await _set_cached(redis, _KEY_SUMMARY, result.model_dump(), _TTL_SUMMARY)
    return result


# ---------------------------------------------------------------------------
# Breakdown analytics
# ---------------------------------------------------------------------------


async def get_breakdown(db: AsyncSession, redis: aioredis.Redis) -> DashboardBreakdown:
    cached = await _get_cached(redis, _KEY_BREAKDOWN)
    if cached:
        return DashboardBreakdown(**cached)

    now = _now()

    # Lines by type
    lt_rows = (
        await db.execute(
            select(
                LineType.code,
                LineType.label,
                func.count(Line.id).label("total"),
                func.count(Line.id).filter(Line.is_active.is_(True)).label("active"),
            )
            .outerjoin(Line, and_(Line.line_type_id == LineType.id, Line.deleted_at.is_(None)))
            .group_by(LineType.code, LineType.label)
            .order_by(LineType.code)
        )
    ).all()
    lines_by_type = [
        LineTypeCount(code=r.code, label=r.label, total=r.total, active=r.active)
        for r in lt_rows
    ]

    # Schedules by day_type
    sched_rows = (
        await db.execute(
            select(
                Schedule.day_type,
                func.count(Schedule.id).label("total"),
                func.count(Schedule.id).filter(Schedule.is_active.is_(True)).label("active"),
            )
            .group_by(Schedule.day_type)
            .order_by(Schedule.day_type)
        )
    ).all()
    schedules_by_day = [
        DayTypeCount(day_type=r.day_type, total=r.total, active=r.active)
        for r in sched_rows
    ]

    # Vehicles by status
    v_active = (
        await db.execute(select(func.count()).where(Vehicle.is_active.is_(True)))
    ).scalar_one()
    v_inactive = (
        await db.execute(select(func.count()).where(Vehicle.is_active.is_(False)))
    ).scalar_one()
    vehicles_by_status = [
        CountByLabel(label="active", count=v_active),
        CountByLabel(label="inactive", count=v_inactive),
    ]

    # Announcements by type
    ann_type_rows = (
        await db.execute(
            select(Announcement.type, func.count(Announcement.id).label("cnt"))
            .group_by(Announcement.type)
            .order_by(Announcement.type)
        )
    ).all()
    announcements_by_type = [
        CountByLabel(label=r.type, count=r.cnt) for r in ann_type_rows
    ]

    # Announcements by status
    ann_published = (
        await db.execute(
            select(func.count()).where(Announcement.is_published.is_(True))
        )
    ).scalar_one()
    ann_draft = (
        await db.execute(
            select(func.count()).where(Announcement.is_published.is_(False))
        )
    ).scalar_one()
    ann_expired = (
        await db.execute(
            select(func.count()).where(
                Announcement.is_published.is_(True),
                Announcement.expires_at.isnot(None),
                Announcement.expires_at <= now,
            )
        )
    ).scalar_one()
    ann_status = AnnouncementStatusBreakdown(
        published=ann_published,
        draft=ann_draft,
        expired=ann_expired,
    )

    # Users by role
    role_rows = (
        await db.execute(
            select(User.role, func.count(User.id).label("cnt"))
            .where(User.deleted_at.is_(None))
            .group_by(User.role)
            .order_by(User.role)
        )
    ).all()
    users_by_role = [CountByLabel(label=r.role, count=r.cnt) for r in role_rows]

    result = DashboardBreakdown(
        lines_by_type=lines_by_type,
        schedules_by_day_type=schedules_by_day,
        vehicles_by_status=vehicles_by_status,
        announcements_by_type=announcements_by_type,
        announcements_by_status=ann_status,
        users_by_role=users_by_role,
    )

    await _set_cached(redis, _KEY_BREAKDOWN, result.model_dump(), _TTL_BREAKDOWN)
    return result


# ---------------------------------------------------------------------------
# Operational overview
# ---------------------------------------------------------------------------


async def get_operations(db: AsyncSession, redis: aioredis.Redis) -> DashboardOperations:
    cached = await _get_cached(redis, _KEY_OPERATIONS)
    if cached:
        return DashboardOperations(**cached)

    now = _now()

    # Active trips with vehicle + line info (single query via selectinload)
    trip_rows = (
        await db.execute(
            select(VehicleTrip)
            .where(VehicleTrip.status == TripStatus.active.value)
            .options(selectinload(VehicleTrip.vehicle), selectinload(VehicleTrip.line))
            .order_by(VehicleTrip.started_at.desc())
            .limit(50)
        )
    ).scalars().all()

    active_trips = [
        ActiveTripItem(
            trip_id=t.id,
            vehicle_id=t.vehicle_id,
            vehicle_plate=t.vehicle.plate if t.vehicle else "—",
            line_id=t.line_id,
            line_code=t.line.code if t.line else "—",
            line_name=t.line.name if t.line else "—",
            direction=t.direction,
            started_at=t.started_at,
        )
        for t in trip_rows
    ]

    # Inactive vehicles
    inactive_v_rows = (
        await db.execute(
            select(Vehicle)
            .where(Vehicle.is_active.is_(False))
            .order_by(Vehicle.plate)
            .limit(50)
        )
    ).scalars().all()
    inactive_vehicles = [
        InactiveVehicleItem(
            id=v.id, plate=v.plate, model=v.model, capacity=v.capacity
        )
        for v in inactive_v_rows
    ]

    # Lines with no active vehicle
    # = active lines whose line_id does NOT appear in any active trip
    active_line_ids_in_trips = (
        select(distinct(VehicleTrip.line_id))
        .where(VehicleTrip.status == TripStatus.active.value)
    )
    no_vehicle_rows = (
        await db.execute(
            select(Line)
            .where(
                Line.is_active.is_(True),
                Line.deleted_at.is_(None),
                Line.id.not_in(active_line_ids_in_trips),
            )
            .order_by(Line.code)
            .limit(50)
        )
    ).scalars().all()
    lines_no_vehicle = [
        LineWithNoVehicleItem(id=l.id, code=l.code, name=l.name)
        for l in no_vehicle_rows
    ]

    # Draft (unpublished) announcements
    draft_rows = (
        await db.execute(
            select(Announcement)
            .where(Announcement.is_published.is_(False))
            .order_by(Announcement.created_at.desc())
            .limit(20)
        )
    ).scalars().all()
    draft_anns = [
        DraftAnnouncementItem(
            id=a.id, title=a.title, type=a.type,
            priority=a.priority, created_at=a.created_at,
        )
        for a in draft_rows
    ]

    # Expired announcements (published but past expires_at)
    expired_rows = (
        await db.execute(
            select(Announcement)
            .where(
                Announcement.is_published.is_(True),
                Announcement.expires_at.isnot(None),
                Announcement.expires_at <= now,
            )
            .order_by(Announcement.expires_at.desc())
            .limit(20)
        )
    ).scalars().all()
    expired_anns = [
        ExpiredAnnouncementItem(
            id=a.id, title=a.title, type=a.type,
            published_at=a.published_at, expires_at=a.expires_at,
        )
        for a in expired_rows
    ]

    result = DashboardOperations(
        active_trips=active_trips,
        inactive_vehicles=inactive_vehicles,
        lines_with_no_active_vehicle=lines_no_vehicle,
        draft_announcements=draft_anns,
        expired_announcements=expired_anns,
    )

    await _set_cached(redis, _KEY_OPERATIONS, result.model_dump(), _TTL_OPERATIONS)
    return result


# ---------------------------------------------------------------------------
# Recent activity
# ---------------------------------------------------------------------------


async def get_recent_activity(
    db: AsyncSession,
    redis: aioredis.Redis,
) -> DashboardRecentActivity:
    cached = await _get_cached(redis, _KEY_RECENT)
    if cached:
        return DashboardRecentActivity(**cached)

    # Recent users (no sensitive fields)
    user_rows = (
        await db.execute(
            select(User)
            .where(User.deleted_at.is_(None))
            .order_by(User.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    recent_users = [
        RecentUserItem(
            id=u.id, full_name=u.full_name,
            role=u.role, is_active=u.is_active, created_at=u.created_at,
        )
        for u in user_rows
    ]

    # Recent lines
    line_rows = (
        await db.execute(
            select(Line)
            .where(Line.deleted_at.is_(None))
            .order_by(Line.updated_at.desc())
            .limit(10)
        )
    ).scalars().all()
    recent_lines = [
        RecentLineItem(
            id=l.id, code=l.code, name=l.name,
            is_active=l.is_active, updated_at=l.updated_at,
        )
        for l in line_rows
    ]

    # Recent announcements
    ann_rows = (
        await db.execute(
            select(Announcement)
            .order_by(Announcement.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    recent_anns = [
        RecentAnnouncementItem(
            id=a.id, title=a.title, type=a.type,
            is_published=a.is_published, created_at=a.created_at,
        )
        for a in ann_rows
    ]

    # Recent trips (with vehicle plate + line code)
    trip_rows = (
        await db.execute(
            select(VehicleTrip)
            .options(selectinload(VehicleTrip.vehicle), selectinload(VehicleTrip.line))
            .order_by(VehicleTrip.started_at.desc())
            .limit(10)
        )
    ).scalars().all()
    recent_trips = [
        RecentTripItem(
            trip_id=t.id,
            vehicle_plate=t.vehicle.plate if t.vehicle else "—",
            line_code=t.line.code if t.line else "—",
            direction=t.direction,
            status=t.status,
            started_at=t.started_at,
        )
        for t in trip_rows
    ]

    result = DashboardRecentActivity(
        users=recent_users,
        lines=recent_lines,
        announcements=recent_anns,
        trips=recent_trips,
    )

    await _set_cached(redis, _KEY_RECENT, result.model_dump(), _TTL_RECENT)
    return result


# ---------------------------------------------------------------------------
# Cache invalidation helper (call after major state changes if needed)
# ---------------------------------------------------------------------------


async def invalidate_dashboard_cache(redis: aioredis.Redis) -> None:
    """Manually bust all dashboard cache keys. Useful after bulk admin actions."""
    await redis.delete(_KEY_SUMMARY, _KEY_BREAKDOWN, _KEY_OPERATIONS, _KEY_RECENT)
