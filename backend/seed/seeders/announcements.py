from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.announcement import Announcement, AnnouncementLine
from app.models.line import Line
from seed.data import ANNOUNCEMENTS


async def seed_announcements(
    db: AsyncSession,
    lines: dict[str, Line],
    admin_id: uuid.UUID,
) -> None:
    """
    Create seed announcements and link them to affected lines.
    Skips any announcement whose title already exists.
    """
    created = 0

    for ad in ANNOUNCEMENTS:
        existing = (
            await db.execute(
                select(Announcement).where(Announcement.title == ad["title"])
            )
        ).scalar_one_or_none()

        if existing:
            continue

        now = datetime.now(timezone.utc)
        expires_at = None
        if ad["expires_in_days"] is not None:
            expires_at = now + timedelta(days=ad["expires_in_days"])

        announcement = Announcement(
            title=ad["title"],
            body=ad["body"],
            type=ad["type"],
            priority=ad["priority"],
            is_published=ad["is_published"],
            published_at=now if ad["is_published"] else None,
            expires_at=expires_at,
            created_by=admin_id,
        )
        db.add(announcement)
        await db.flush()

        for code in ad["affected_line_codes"]:
            line = lines.get(code)
            if line:
                db.add(AnnouncementLine(
                    announcement_id=announcement.id,
                    line_id=line.id,
                ))

        created += 1

    await db.flush()
    print(f"  ✓ {created} announcements created")
