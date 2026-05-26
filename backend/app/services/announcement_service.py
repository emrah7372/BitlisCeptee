from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as aioredis
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.enums import Platform
from app.models.announcement import Announcement, AnnouncementLine
from app.models.favorite import NotificationSetting, PushToken
from app.models.line import Line
from app.schemas.announcement import (
    AnnouncementCreate,
    AnnouncementPublicResponse,
    AnnouncementResponse,
    AnnouncementUpdate,
    NotificationSettingUpdate,
    PushTokenRegisterRequest,
)

# ---------------------------------------------------------------------------
# Redis key
# ---------------------------------------------------------------------------

_ACTIVE_CACHE_KEY = "cache:v1:announcements:active"
# Short TTL + explicit invalidation on every write = "near-real-time".
# The public GET /announcements endpoint is the mobile app's heartbeat for
# unread-badge refresh; a 5-minute window made new admin posts feel broken.
# 15s is low enough that even a missed invalidate self-heals within one
# tab-switch and high enough to absorb bursty user traffic.
_ACTIVE_CACHE_TTL = 15


# ---------------------------------------------------------------------------
# Domain errors
# ---------------------------------------------------------------------------


class AnnouncementServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class AnnouncementNotFoundError(AnnouncementServiceError):
    def __init__(self) -> None:
        super().__init__("Announcement not found.", status_code=404)


class AlreadyPublishedError(AnnouncementServiceError):
    def __init__(self) -> None:
        super().__init__("Announcement is already published.", status_code=409)


class NotPublishedError(AnnouncementServiceError):
    def __init__(self) -> None:
        super().__init__("Announcement is not published.", status_code=409)


class InvalidExpiryError(AnnouncementServiceError):
    def __init__(self) -> None:
        super().__init__("expires_at must be a future datetime.", status_code=422)


class LineNotFoundError(AnnouncementServiceError):
    def __init__(self, line_id: uuid.UUID) -> None:
        super().__init__(f"Line '{line_id}' not found or inactive.", status_code=422)


class PushTokenNotFoundError(AnnouncementServiceError):
    def __init__(self) -> None:
        super().__init__("Push token not found.", status_code=404)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _load_announcement(
    announcement_id: uuid.UUID,
    db: AsyncSession,
) -> Announcement:
    result = await db.execute(
        select(Announcement)
        .where(Announcement.id == announcement_id)
        .options(selectinload(Announcement.announcement_lines))
    )
    ann = result.scalar_one_or_none()
    if not ann:
        raise AnnouncementNotFoundError()
    return ann


def _is_currently_active(ann: Announcement) -> bool:
    """True when announcement is published and within its validity window."""
    if not ann.is_published:
        return False
    now = _now()
    # If published_at is set, check it's not in the future
    if ann.published_at:
        pub = ann.published_at
        if hasattr(pub, "tzinfo") and pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)
        if pub > now:
            return False
    # Check expiry
    if ann.expires_at:
        exp = ann.expires_at
        if hasattr(exp, "tzinfo") and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= now:
            return False
    return True


def _build_response(ann: Announcement) -> AnnouncementResponse:
    return AnnouncementResponse(
        id=ann.id,
        title=ann.title,
        body=ann.body,
        type=ann.type,
        priority=ann.priority,
        is_pinned=ann.is_pinned,
        image_url=ann.image_url,
        is_published=ann.is_published,
        published_at=ann.published_at,
        expires_at=ann.expires_at,
        line_ids=[al.line_id for al in ann.announcement_lines],
        created_at=ann.created_at,
        updated_at=ann.updated_at,
    )


def _build_public_response(ann: Announcement) -> AnnouncementPublicResponse:
    return AnnouncementPublicResponse(
        id=ann.id,
        title=ann.title,
        body=ann.body,
        type=ann.type,
        priority=ann.priority,
        is_pinned=ann.is_pinned,
        image_url=ann.image_url,
        published_at=ann.published_at,
        expires_at=ann.expires_at,
        line_ids=[al.line_id for al in ann.announcement_lines],
    )


async def _validate_line_ids(line_ids: list[uuid.UUID], db: AsyncSession) -> None:
    """Ensure all provided line_ids exist and are active."""
    if not line_ids:
        return
    found = {
        row
        for row in (
            await db.execute(
                select(Line.id).where(
                    Line.id.in_(line_ids),
                    Line.deleted_at.is_(None),
                    Line.is_active.is_(True),
                )
            )
        ).scalars()
    }
    for lid in line_ids:
        if lid not in found:
            raise LineNotFoundError(lid)


async def _replace_line_associations(
    ann: Announcement,
    line_ids: list[uuid.UUID],
    db: AsyncSession,
) -> None:
    """Atomically replace all AnnouncementLine rows for this announcement."""
    await db.execute(
        delete(AnnouncementLine).where(AnnouncementLine.announcement_id == ann.id)
    )
    for lid in line_ids:
        db.add(AnnouncementLine(announcement_id=ann.id, line_id=lid))
    await db.flush()
    # Reload announcement_lines on the ORM object
    await db.refresh(ann, ["announcement_lines"])


async def _refresh_for_response(ann: Announcement, db: AsyncSession) -> None:
    """Re-hydrate every attribute we serialize.

    After `flush()` SQLAlchemy marks all attributes expired. A narrow
    `refresh(ann, ["announcement_lines"])` reloads just that relationship and
    leaves scalars (created_at, updated_at, ...) flagged for lazy-load. When
    `_build_response` later touches `updated_at`, SQLAlchemy fires a synchronous
    reload through the async driver and we get `MissingGreenlet`.

    Refreshing without an attribute list reloads every mapped column in one
    async round-trip, then we pull the relationship explicitly.
    """
    await db.refresh(ann)
    await db.refresh(ann, ["announcement_lines"])


async def _invalidate_cache(redis: aioredis.Redis) -> None:
    await redis.delete(_ACTIVE_CACHE_KEY)


# ---------------------------------------------------------------------------
# Announcement CRUD
# ---------------------------------------------------------------------------


async def get_announcement_by_id(
    announcement_id: uuid.UUID,
    db: AsyncSession,
    *,
    include_unpublished: bool = True,
) -> Announcement:
    q = (
        select(Announcement)
        .where(Announcement.id == announcement_id)
        .options(selectinload(Announcement.announcement_lines))
    )
    if not include_unpublished:
        q = q.where(Announcement.is_published.is_(True))
    ann = (await db.execute(q)).scalar_one_or_none()
    if not ann:
        raise AnnouncementNotFoundError()
    return ann


async def list_announcements(
    db: AsyncSession,
    *,
    is_published: bool | None = None,
    is_active: bool | None = None,
    line_id: uuid.UUID | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Announcement], int]:
    """
    Admin-facing list with flexible filters.
    is_active=True  → published AND within validity window
    is_active=False → NOT published OR expired
    """
    q = (
        select(Announcement)
        .options(selectinload(Announcement.announcement_lines))
    )

    if is_published is not None:
        q = q.where(Announcement.is_published.is_(is_published))

    if is_active is True:
        now = _now()
        q = q.where(
            Announcement.is_published.is_(True),
            or_(
                Announcement.published_at.is_(None),
                Announcement.published_at <= now,
            ),
            or_(
                Announcement.expires_at.is_(None),
                Announcement.expires_at > now,
            ),
        )
    elif is_active is False:
        now = _now()
        q = q.where(
            or_(
                Announcement.is_published.is_(False),
                and_(
                    Announcement.expires_at.isnot(None),
                    Announcement.expires_at <= now,
                ),
            )
        )

    if line_id is not None:
        q = q.join(
            AnnouncementLine,
            AnnouncementLine.announcement_id == Announcement.id,
        ).where(AnnouncementLine.line_id == line_id)

    total: int = (
        await db.execute(select(func.count()).select_from(q.subquery()))
    ).scalar_one()

    items = list(
        (
            await db.execute(
                q.order_by(
                    Announcement.is_pinned.desc(),
                    Announcement.priority.desc(),
                    Announcement.created_at.desc(),
                )
                .offset(skip)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return items, total


async def create_announcement(
    data: AnnouncementCreate,
    created_by: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> Announcement:
    if data.expires_at and data.expires_at <= _now():
        raise InvalidExpiryError()

    await _validate_line_ids(data.line_ids, db)

    ann = Announcement(
        title=data.title.strip(),
        body=data.body.strip(),
        type=data.type.value,
        priority=data.priority,
        is_pinned=data.is_pinned,
        image_url=(data.image_url.strip() if data.image_url else None),
        is_published=False,
        expires_at=data.expires_at,
        created_by=created_by,
        updated_by=created_by,
    )
    db.add(ann)
    await db.flush()

    for lid in data.line_ids:
        db.add(AnnouncementLine(announcement_id=ann.id, line_id=lid))
    await db.flush()

    await _refresh_for_response(ann, db)
    return ann


async def update_announcement(
    announcement_id: uuid.UUID,
    data: AnnouncementUpdate,
    updated_by: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> Announcement:
    ann = await _load_announcement(announcement_id, db)
    updates = data.model_dump(exclude_unset=True)

    if "expires_at" in updates and updates["expires_at"] is not None:
        if updates["expires_at"] <= _now():
            raise InvalidExpiryError()

    if "line_ids" in updates and updates["line_ids"] is not None:
        await _validate_line_ids(updates["line_ids"], db)
        await _replace_line_associations(ann, updates["line_ids"], db)

    if "title" in updates:
        ann.title = updates["title"].strip()
    if "body" in updates:
        ann.body = updates["body"].strip()
    if "type" in updates:
        ann.type = updates["type"].value if hasattr(updates["type"], "value") else updates["type"]
    if "priority" in updates:
        ann.priority = updates["priority"]
    if "is_pinned" in updates and updates["is_pinned"] is not None:
        ann.is_pinned = updates["is_pinned"]
    if "image_url" in updates:
        raw = updates["image_url"]
        ann.image_url = raw.strip() if isinstance(raw, str) and raw.strip() else None
    if "expires_at" in updates:
        ann.expires_at = updates["expires_at"]

    ann.updated_by = updated_by
    await db.flush()
    await _refresh_for_response(ann, db)
    await _invalidate_cache(redis)
    return ann


async def publish_announcement(
    announcement_id: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> Announcement:
    ann = await _load_announcement(announcement_id, db)
    if ann.is_published:
        raise AlreadyPublishedError()

    # Validate expiry is still in the future if set
    if ann.expires_at:
        exp = ann.expires_at
        if hasattr(exp, "tzinfo") and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= _now():
            raise InvalidExpiryError()

    ann.is_published = True
    ann.published_at = _now()
    await db.flush()
    await _refresh_for_response(ann, db)
    await _invalidate_cache(redis)

    # Note: push fan-out is no longer scheduled inline here.
    #
    # We used to do `asyncio.create_task(dispatch_announcement_push(...))`
    # right after flush, but `flush()` only marks the row dirty — the
    # enclosing `get_db` dependency commits afterwards. The detached task
    # opened its OWN session and raced the commit, occasionally reading
    # the pre-publish row state (and bubbling `MissingGreenlet` back up
    # as a 500 on the caller).
    #
    # The router now queues `dispatch_announcement_push` as a FastAPI
    # BackgroundTask, which only runs after the response has been flushed
    # and the outer session has been committed. That gives the dispatcher
    # a clean, post-commit view of the database.

    return ann


async def unpublish_announcement(
    announcement_id: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> Announcement:
    ann = await _load_announcement(announcement_id, db)
    if not ann.is_published:
        raise NotPublishedError()

    ann.is_published = False
    await db.flush()
    await _refresh_for_response(ann, db)
    await _invalidate_cache(redis)
    return ann


async def delete_announcement(
    announcement_id: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> None:
    ann = await _load_announcement(announcement_id, db)
    await db.delete(ann)
    await db.flush()
    await _invalidate_cache(redis)


# ---------------------------------------------------------------------------
# Public (mobile) announcement feed
# ---------------------------------------------------------------------------


async def get_active_public_announcements(
    db: AsyncSession,
    redis: aioredis.Redis,
    *,
    line_id: uuid.UUID | None = None,
) -> list[AnnouncementPublicResponse]:
    """
    Returns currently active published announcements for mobile.
    Global list is Redis-cached for 5 minutes.
    Per-line queries bypass cache (lower volume, always fresh).
    """
    if line_id is None:
        # Try cache
        cached = await redis.get(_ACTIVE_CACHE_KEY)
        if cached:
            raw: list[dict] = json.loads(cached)
            return [AnnouncementPublicResponse(**item) for item in raw]

    now = _now()
    q = (
        select(Announcement)
        .options(selectinload(Announcement.announcement_lines))
        .where(
            Announcement.is_published.is_(True),
            or_(
                Announcement.published_at.is_(None),
                Announcement.published_at <= now,
            ),
            or_(
                Announcement.expires_at.is_(None),
                Announcement.expires_at > now,
            ),
        )
        .order_by(
            Announcement.is_pinned.desc(),
            Announcement.priority.desc(),
            Announcement.published_at.desc(),
        )
    )

    if line_id is not None:
        # Return global announcements + announcements targeting this specific line
        q = q.where(
            or_(
                # Global: has no line associations
                ~Announcement.id.in_(
                    select(AnnouncementLine.announcement_id).distinct()
                ),
                # Line-specific: targets this line
                Announcement.id.in_(
                    select(AnnouncementLine.announcement_id).where(
                        AnnouncementLine.line_id == line_id
                    )
                ),
            )
        )

    rows = list((await db.execute(q)).scalars().all())
    result = [_build_public_response(a) for a in rows]

    # Cache global list only
    if line_id is None:
        payload = [r.model_dump(mode="json") for r in result]
        await redis.set(_ACTIVE_CACHE_KEY, json.dumps(payload), ex=_ACTIVE_CACHE_TTL)

    return result


# ---------------------------------------------------------------------------
# Notification settings
# ---------------------------------------------------------------------------


async def get_or_create_notification_settings(
    user_id: uuid.UUID,
    db: AsyncSession,
) -> NotificationSetting:
    """
    Fetch existing settings or create defaults.
    Called when user first accesses their settings.
    """
    result = await db.execute(
        select(NotificationSetting).where(NotificationSetting.user_id == user_id)
    )
    settings = result.scalar_one_or_none()
    if not settings:
        settings = NotificationSetting(
            user_id=user_id,
            announcements_enabled=True,
            favorite_line_alerts=True,
        )
        db.add(settings)
        await db.flush()
        await db.refresh(settings)
    return settings


async def update_notification_settings(
    user_id: uuid.UUID,
    data: NotificationSettingUpdate,
    db: AsyncSession,
) -> NotificationSetting:
    settings = await get_or_create_notification_settings(user_id, db)
    updates = data.model_dump(exclude_unset=True)

    if "announcements_enabled" in updates:
        settings.announcements_enabled = updates["announcements_enabled"]
    if "favorite_line_alerts" in updates:
        settings.favorite_line_alerts = updates["favorite_line_alerts"]

    await db.flush()
    await db.refresh(settings)
    return settings


# ---------------------------------------------------------------------------
# Push token management
# ---------------------------------------------------------------------------


async def register_push_token(
    user_id: uuid.UUID,
    data: PushTokenRegisterRequest,
    db: AsyncSession,
) -> PushToken:
    """
    Idempotent registration:
    - Token exists for this user → return as-is (no-op)
    - Token exists for different user → reassign to this user
    - Token doesn't exist → create new
    """
    existing = (
        await db.execute(select(PushToken).where(PushToken.token == data.token))
    ).scalar_one_or_none()

    if existing:
        if existing.user_id == user_id:
            return existing
        # Reassign: token moved to a new user (device re-registered)
        existing.user_id = user_id
        existing.platform = data.platform.value
        await db.flush()
        await db.refresh(existing)
        return existing

    token = PushToken(
        user_id=user_id,
        token=data.token,
        platform=data.platform.value,
    )
    db.add(token)
    await db.flush()
    await db.refresh(token)
    return token


async def remove_push_token(
    token_value: str,
    user_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    result = await db.execute(
        select(PushToken).where(
            PushToken.token == token_value,
            PushToken.user_id == user_id,
        )
    )
    token = result.scalar_one_or_none()
    if not token:
        raise PushTokenNotFoundError()
    await db.delete(token)
    await db.flush()


async def list_user_push_tokens(user_id: uuid.UUID, db: AsyncSession) -> list[PushToken]:
    result = await db.execute(
        select(PushToken).where(PushToken.user_id == user_id)
    )
    return list(result.scalars().all())
