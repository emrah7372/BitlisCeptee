"""Announcement → in-app notification fan-out.

When an admin publishes an announcement, every eligible user should find
a corresponding entry in their bell-icon inbox the next time the mobile
app refreshes (tab-switch / app-resume / 15s poll). That translation —
announcement -> per-user Notification rows — is what this module does.

There is no FCM / APNs call here by design. The mobile app is polling
(see `mobile/lib/core/refresh_bus.dart`), so delivery is a DB insert
rather than a network send.

Flow:
    admin publishes announcement
        → publish_announcement() in announcement_service
        → admin_publish_announcement router queues dispatch_announcement_push()
          as a FastAPI BackgroundTask (runs *after* the HTTP response and
          DB commit)
        → this module resolves recipients respecting NotificationSetting
          and line-favourite targeting, then inserts one Notification row
          per recipient.
"""
from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.announcement import Announcement, AnnouncementLine
from app.services.notification_service import fanout, resolve_recipients

logger = logging.getLogger("bitliscepte.push")


# ---------------------------------------------------------------------------
# Public entrypoint
# ---------------------------------------------------------------------------


async def dispatch_announcement_push(
    announcement_id: uuid.UUID,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Fan out in-app notifications for a just-published announcement.

    Opens its own DB session so it can run detached from the HTTP request
    that triggered it — the router schedules it via FastAPI's
    `BackgroundTasks`, which run after the response is flushed.
    """
    async with session_factory() as db:
        try:
            ann = (
                await db.execute(
                    select(Announcement).where(Announcement.id == announcement_id)
                )
            ).scalar_one_or_none()
            if ann is None or not ann.is_published:
                logger.info(
                    "notif.skip announcement_id=%s reason=not_published_or_missing",
                    announcement_id,
                )
                return

            # Targeted line list — empty means a global announcement.
            line_rows = (
                await db.execute(
                    select(AnnouncementLine.line_id).where(
                        AnnouncementLine.announcement_id == ann.id,
                    )
                )
            ).scalars().all()
            target_line_ids = list(line_rows) or None

            recipients = await resolve_recipients(
                db,
                target_user_ids=None,
                target_line_ids=target_line_ids,
                only_active_users=True,
                respect_user_settings=True,
            )

            if not recipients:
                logger.info(
                    "notif.plan announcement_id=%s users=0 — nobody eligible",
                    ann.id,
                )
                return

            delivered = await fanout(
                db,
                user_ids=recipients,
                title=ann.title,
                body=ann.body,
                type="announcement",
                source_type="announcement",
                source_id=ann.id,
            )
            await db.commit()

            logger.info(
                "notif.done announcement_id=%s users=%d delivered=%d",
                ann.id,
                len(recipients),
                delivered,
            )
        except Exception:
            logger.exception(
                "notif.dispatch_failed announcement_id=%s", announcement_id
            )
            # Session is closed on exit — nothing to rollback explicitly.
