from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.stop import Stop
from seed.data import STOPS


async def seed_stops(db: AsyncSession) -> dict[str, Stop]:
    """
    Create seed stops.
    Skips any stop whose code already exists.

    Returns: {code: Stop}
    """
    result: dict[str, Stop] = {}
    created = 0

    for s in STOPS:
        existing = (
            await db.execute(select(Stop).where(Stop.code == s["code"]))
        ).scalar_one_or_none()

        if existing:
            result[s["code"]] = existing
            continue

        stop = Stop(
            name=s["name"],
            code=s["code"],
            latitude=s["latitude"],
            longitude=s["longitude"],
            is_terminal=s["is_terminal"],
            is_active=s["is_active"],
        )
        db.add(stop)
        result[s["code"]] = stop
        created += 1

    await db.flush()
    print(f"  ✓ {created} stops created  ({len(result) - created} already existed)")
    return result
