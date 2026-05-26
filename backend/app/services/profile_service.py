from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.favorite import FavoriteLine, FavoriteStop, NotificationSetting
from app.models.line import Line
from app.models.stop import Stop
from app.models.user import User


# ---------------------------------------------------------------------------
# Service error
# ---------------------------------------------------------------------------


class ProfileError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code


# ---------------------------------------------------------------------------
# Redis key helpers
# ---------------------------------------------------------------------------

_FAV_LINES_KEY = "me:fav_lines:{user_id}"   # JSON list of line UUIDs, TTL 120s
_NOTIF_KEY = "me:notif:{user_id}"            # JSON object, TTL 60s


def _fav_lines_key(user_id: uuid.UUID) -> str:
    return _FAV_LINES_KEY.format(user_id=str(user_id))


def _notif_key(user_id: uuid.UUID) -> str:
    return _NOTIF_KEY.format(user_id=str(user_id))


# ---------------------------------------------------------------------------
# Profile — read / update
# ---------------------------------------------------------------------------


async def update_profile(
    user: User,
    data: dict,
    db: AsyncSession,
) -> User:
    """
    Partial update of safe profile fields.

    - email/phone uniqueness is validated against non-deleted users.
    - role, is_active, password_hash are intentionally not settable here.
    """
    email = data.get("email")
    phone = data.get("phone")
    full_name = data.get("full_name")

    if email is not None:
        conflict = await db.execute(
            select(User).where(
                User.email == email,
                User.id != user.id,
                User.deleted_at.is_(None),
            )
        )
        if conflict.scalar_one_or_none():
            raise ProfileError("Email is already in use by another account.", status_code=409)
        user.email = email

    if phone is not None:
        conflict = await db.execute(
            select(User).where(
                User.phone == phone,
                User.id != user.id,
                User.deleted_at.is_(None),
            )
        )
        if conflict.scalar_one_or_none():
            raise ProfileError("Phone number is already in use by another account.", status_code=409)
        user.phone = phone

    if full_name is not None:
        user.full_name = full_name

    await db.flush()
    await db.refresh(user)
    return user


# ---------------------------------------------------------------------------
# Favorite lines
# ---------------------------------------------------------------------------


async def get_favorite_lines(
    user_id: uuid.UUID,
    db: AsyncSession,
) -> list[dict]:
    """
    Return the user's favorited lines joined with current line data.
    Lines that have been soft-deleted are excluded.
    """
    result = await db.execute(
        select(FavoriteLine, Line)
        .join(Line, FavoriteLine.line_id == Line.id)
        .where(
            FavoriteLine.user_id == user_id,
            Line.deleted_at.is_(None),
        )
        .order_by(FavoriteLine.created_at.desc())
    )
    rows = result.all()
    return [
        {
            "id": row.Line.id,
            "code": row.Line.code,
            "name": row.Line.name,
            "origin_label": row.Line.origin_label,
            "destination_label": row.Line.destination_label,
            "color_hex": row.Line.color_hex,
            "is_active": row.Line.is_active,
            "added_at": row.FavoriteLine.created_at,
        }
        for row in rows
    ]


async def add_favorite_line(
    user_id: uuid.UUID,
    line_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """
    Add a line to the user's favorites.
    Raises 404 if line does not exist (or is soft-deleted).
    Raises 409 if already favorited.
    Invalidates the Redis favorites cache.
    """
    from app.redis_client import redis_client

    line_result = await db.execute(
        select(Line).where(Line.id == line_id, Line.deleted_at.is_(None))
    )
    if not line_result.scalar_one_or_none():
        raise ProfileError("Line not found.", status_code=404)

    existing = await db.execute(
        select(FavoriteLine).where(
            FavoriteLine.user_id == user_id,
            FavoriteLine.line_id == line_id,
        )
    )
    if existing.scalar_one_or_none():
        raise ProfileError("Line is already in your favorites.", status_code=409)

    db.add(FavoriteLine(user_id=user_id, line_id=line_id))
    await db.flush()

    # Invalidate cache
    await redis_client.delete(_fav_lines_key(user_id))


async def remove_favorite_line(
    user_id: uuid.UUID,
    line_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """
    Remove a line from the user's favorites.
    Raises 404 if the favorite does not exist.
    Invalidates the Redis favorites cache.
    """
    from app.redis_client import redis_client

    result = await db.execute(
        select(FavoriteLine).where(
            FavoriteLine.user_id == user_id,
            FavoriteLine.line_id == line_id,
        )
    )
    fav = result.scalar_one_or_none()
    if not fav:
        raise ProfileError("This line is not in your favorites.", status_code=404)

    await db.delete(fav)
    await db.flush()

    # Invalidate cache
    await redis_client.delete(_fav_lines_key(user_id))


# ---------------------------------------------------------------------------
# Favorite stops
# ---------------------------------------------------------------------------


async def get_favorite_stops(
    user_id: uuid.UUID,
    db: AsyncSession,
) -> list[dict]:
    """
    Return the user's favorited stops joined with current stop data.
    Soft-deleted stops are excluded.
    """
    result = await db.execute(
        select(FavoriteStop, Stop)
        .join(Stop, FavoriteStop.stop_id == Stop.id)
        .where(
            FavoriteStop.user_id == user_id,
            Stop.deleted_at.is_(None),
        )
        .order_by(FavoriteStop.created_at.desc())
    )
    rows = result.all()
    return [
        {
            "id": row.Stop.id,
            "name": row.Stop.name,
            "code": row.Stop.code,
            "latitude": float(row.Stop.latitude),
            "longitude": float(row.Stop.longitude),
            "is_terminal": row.Stop.is_terminal,
            "is_active": row.Stop.is_active,
            "added_at": row.FavoriteStop.created_at,
        }
        for row in rows
    ]


async def add_favorite_stop(
    user_id: uuid.UUID,
    stop_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """
    Add a stop to the user's favorites.
    Raises 404 if stop does not exist (or is soft-deleted).
    Raises 409 if already favorited.
    """
    stop_result = await db.execute(
        select(Stop).where(Stop.id == stop_id, Stop.deleted_at.is_(None))
    )
    if not stop_result.scalar_one_or_none():
        raise ProfileError("Stop not found.", status_code=404)

    existing = await db.execute(
        select(FavoriteStop).where(
            FavoriteStop.user_id == user_id,
            FavoriteStop.stop_id == stop_id,
        )
    )
    if existing.scalar_one_or_none():
        raise ProfileError("Stop is already in your favorites.", status_code=409)

    db.add(FavoriteStop(user_id=user_id, stop_id=stop_id))
    await db.flush()


async def remove_favorite_stop(
    user_id: uuid.UUID,
    stop_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """
    Remove a stop from the user's favorites.
    Raises 404 if the favorite does not exist.
    """
    result = await db.execute(
        select(FavoriteStop).where(
            FavoriteStop.user_id == user_id,
            FavoriteStop.stop_id == stop_id,
        )
    )
    fav = result.scalar_one_or_none()
    if not fav:
        raise ProfileError("This stop is not in your favorites.", status_code=404)

    await db.delete(fav)
    await db.flush()


# ---------------------------------------------------------------------------
# Notification settings
# ---------------------------------------------------------------------------


async def get_notification_settings(
    user_id: uuid.UUID,
    db: AsyncSession,
) -> NotificationSetting:
    """
    Return notification settings for the user.
    Creates a default row (all enabled) if none exists yet.
    Uses Redis cache (TTL 60s) to reduce DB hits on repeated reads.
    """
    from app.redis_client import redis_client

    cache_key = _notif_key(user_id)
    cached = await redis_client.get(cache_key)
    if cached:
        raw = json.loads(cached)
        # Build a detached-like object from cache
        ns = NotificationSetting(
            user_id=user_id,
            announcements_enabled=raw["announcements_enabled"],
            favorite_line_alerts=raw["favorite_line_alerts"],
        )
        # Restore updated_at from cached ISO string
        ns.updated_at = datetime.fromisoformat(raw["updated_at"])
        return ns

    result = await db.execute(
        select(NotificationSetting).where(NotificationSetting.user_id == user_id)
    )
    ns = result.scalar_one_or_none()

    if not ns:
        ns = NotificationSetting(user_id=user_id)
        db.add(ns)
        await db.flush()
        await db.refresh(ns)

    # Populate cache
    await redis_client.setex(
        cache_key,
        60,
        json.dumps({
            "announcements_enabled": ns.announcements_enabled,
            "favorite_line_alerts": ns.favorite_line_alerts,
            "updated_at": ns.updated_at.isoformat() if hasattr(ns.updated_at, "isoformat") else str(ns.updated_at),
        }),
    )

    return ns


async def update_notification_settings(
    user_id: uuid.UUID,
    data: dict,
    db: AsyncSession,
) -> NotificationSetting:
    """
    Partially update notification settings.
    Only fields explicitly passed (not None) are changed.
    Invalidates the Redis cache on success.
    """
    from app.redis_client import redis_client

    result = await db.execute(
        select(NotificationSetting).where(NotificationSetting.user_id == user_id)
    )
    ns = result.scalar_one_or_none()

    if not ns:
        ns = NotificationSetting(user_id=user_id)
        db.add(ns)

    if data.get("announcements_enabled") is not None:
        ns.announcements_enabled = data["announcements_enabled"]

    if data.get("favorite_line_alerts") is not None:
        ns.favorite_line_alerts = data["favorite_line_alerts"]

    ns.updated_at = datetime.now(timezone.utc)

    await db.flush()
    await db.refresh(ns)

    # Invalidate cache so next GET reads fresh data
    await redis_client.delete(_notif_key(user_id))

    return ns
