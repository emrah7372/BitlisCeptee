from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.favorite import FavoriteLine, FavoriteStop, NotificationSetting
from app.models.line import Line
from app.models.stop import Stop
from app.models.user import User
from seed.data import FAVORITE_LINE_CODES, FAVORITE_STOP_CODES


async def seed_favorites(
    db: AsyncSession,
    normal_user: User,
    lines: dict[str, Line],
    stops: dict[str, Stop],
) -> None:
    """
    Create favorite lines, favorite stops, and notification settings
    for the normal user account.
    Skips if the user already has favorites.
    """
    # Check if already seeded
    existing_fav = (
        await db.execute(
            select(FavoriteLine).where(FavoriteLine.user_id == normal_user.id).limit(1)
        )
    ).scalar_one_or_none()

    if existing_fav:
        print("  → favorites already exist for demo user, skipping")
        return

    fav_lines = 0
    for code in FAVORITE_LINE_CODES:
        line = lines.get(code)
        if line:
            db.add(FavoriteLine(user_id=normal_user.id, line_id=line.id))
            fav_lines += 1

    fav_stops = 0
    for code in FAVORITE_STOP_CODES:
        stop = stops.get(code)
        if stop:
            db.add(FavoriteStop(user_id=normal_user.id, stop_id=stop.id))
            fav_stops += 1

    # Notification settings with sensible defaults
    db.add(NotificationSetting(
        user_id=normal_user.id,
        announcements_enabled=True,
        favorite_line_alerts=True,
    ))

    await db.flush()
    print(f"  ✓ {fav_lines} favorite lines, {fav_stops} favorite stops, notification settings")
