"""In-app notification service.

All mutation/read logic for the `notifications` table lives here so the
API layer is thin and the dispatcher has a single entry point to call
when it fans out an announcement.

Design decisions:
  - One row per (user, notification). No join-to-read to compute unread.
  - `respect_user_settings=True` honours NotificationSetting the same way
    push fan-out would. Forced broadcasts opt out of this.
  - Batched INSERT keeps a 10k-user blast well under the Postgres
    statement size limit and well under a second.
  - No soft-delete. Users rarely re-read dismissed notifications; a hard
    DELETE keeps the hot index tiny.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Iterable

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.favorite import FavoriteLine, NotificationSetting
from app.models.notification import Notification
from app.models.user import User

# Conservative batch: Postgres handles much larger inserts, but 1k keeps
# memory bounded if a future caller forgets to cap its recipient set.
_BATCH_SIZE = 1000


# ---------------------------------------------------------------------------
# Targeting
# ---------------------------------------------------------------------------


async def resolve_recipients(
    db: AsyncSession,
    *,
    target_user_ids: list[uuid.UUID] | None = None,
    target_line_ids: list[uuid.UUID] | None = None,
    only_active_users: bool = True,
    respect_user_settings: bool = True,
) -> list[uuid.UUID]:
    """Return the user IDs that should receive a notification under these rules.

    Rules compose — all provided filters are AND-ed together. If no
    filters are given, returns every active user (with settings respected
    when `respect_user_settings` is True).
    """
    stmt = select(User.id).select_from(User)

    if only_active_users:
        stmt = stmt.where(User.is_active.is_(True), User.deleted_at.is_(None))

    if target_user_ids is not None:
        stmt = stmt.where(User.id.in_(target_user_ids))

    if target_line_ids is not None:
        stmt = (
            stmt.join(FavoriteLine, FavoriteLine.user_id == User.id)
            .where(FavoriteLine.line_id.in_(target_line_ids))
            .distinct()
        )

    if respect_user_settings:
        # LEFT JOIN so users with no settings row default to enabled.
        stmt = stmt.join(
            NotificationSetting,
            NotificationSetting.user_id == User.id,
            isouter=True,
        ).where(
            or_(
                NotificationSetting.announcements_enabled.is_(None),
                NotificationSetting.announcements_enabled.is_(True),
            )
        )

    return list((await db.execute(stmt)).scalars().all())


# ---------------------------------------------------------------------------
# Fan-out
# ---------------------------------------------------------------------------


def _chunked(items: list[uuid.UUID], size: int) -> Iterable[list[uuid.UUID]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


async def fanout(
    db: AsyncSession,
    *,
    user_ids: list[uuid.UUID],
    title: str,
    body: str,
    type: str = "system",
    channel: str = "inapp",
    source_type: str | None = None,
    source_id: uuid.UUID | None = None,
) -> int:
    """Insert one Notification row per recipient. Returns rows inserted."""
    if not user_ids:
        return 0

    inserted = 0
    for chunk in _chunked(user_ids, _BATCH_SIZE):
        values = [
            {
                "user_id": uid,
                "title": title,
                "body": body,
                "type": type,
                "channel": channel,
                "source_type": source_type,
                "source_id": source_id,
            }
            for uid in chunk
        ]
        # No ON CONFLICT: there's no natural unique key across users, and
        # duplicate bell notifications are not a real concern here. If an
        # admin double-clicks "Send" the audit surface will show both.
        stmt = pg_insert(Notification).values(values)
        result = await db.execute(stmt)
        inserted += result.rowcount or len(values)

    await db.flush()
    return inserted


async def get_user_emails(
    db: AsyncSession,
    *,
    user_ids: list[uuid.UUID],
) -> list[tuple[str, str]]:
    """Return (email, full_name) pairs for the given user IDs.

    Filters out users without an email address (OAuth accounts that skipped it).
    """
    if not user_ids:
        return []
    stmt = select(User.email, User.full_name).where(
        User.id.in_(user_ids),
        User.email.isnot(None),
        User.email != "",
    )
    rows = (await db.execute(stmt)).all()
    return [(r.email, r.full_name or "") for r in rows]


# ---------------------------------------------------------------------------
# Read queries
# ---------------------------------------------------------------------------


async def list_for_user(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    limit: int = 50,
    before: datetime | None = None,
    unread_only: bool = False,
) -> list[Notification]:
    """Newest-first page of notifications for a user.

    `before` is a cursor — pass the oldest `created_at` you already have
    to get the next page. We don't use offset because new rows shift it.
    """
    stmt = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )
    if before is not None:
        stmt = stmt.where(Notification.created_at < before)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return list((await db.execute(stmt)).scalars().all())


async def unread_count(db: AsyncSession, *, user_id: uuid.UUID) -> int:
    """How many unread notifications this user has. Powers the bell badge."""
    stmt = select(func.count(Notification.id)).where(
        and_(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    )
    return int((await db.execute(stmt)).scalar_one())


# ---------------------------------------------------------------------------
# Mutations
# ---------------------------------------------------------------------------


async def mark_read(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    ids: list[uuid.UUID] | None = None,
) -> int:
    """Mark the given notifications read, or all of them when `ids` is None/empty.

    Only touches rows owned by `user_id` — no cross-user leak even if the
    caller passes a notification from another account.
    """
    now = datetime.now(timezone.utc)
    stmt = (
        update(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True, read_at=now)
    )
    if ids:
        stmt = stmt.where(Notification.id.in_(ids))
    result = await db.execute(stmt)
    await db.flush()
    return int(result.rowcount or 0)


async def delete_for_user(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    notification_id: uuid.UUID,
) -> bool:
    """Hard-delete a single notification if it belongs to the user."""
    from sqlalchemy import delete

    stmt = delete(Notification).where(
        Notification.id == notification_id,
        Notification.user_id == user_id,
    )
    result = await db.execute(stmt)
    await db.flush()
    return (result.rowcount or 0) > 0


async def admin_delete(
    db: AsyncSession,
    *,
    notification_id: uuid.UUID,
) -> bool:
    """Hard-delete any notification by ID (admin, no ownership check)."""
    from sqlalchemy import delete

    stmt = delete(Notification).where(Notification.id == notification_id)
    result = await db.execute(stmt)
    await db.flush()
    return (result.rowcount or 0) > 0
