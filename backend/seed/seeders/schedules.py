from __future__ import annotations

import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.line import Line
from app.models.schedule import Schedule, ScheduleTime
from seed.data import SCHEDULE_PATTERNS, SCHEDULE_NAME_MAP


async def seed_schedules(
    db: AsyncSession,
    lines: dict[str, Line],
) -> None:
    """
    Create schedules and their departure times for every line.

    One Schedule row per (line, day_type, direction) combination.
    Skips lines that already have any schedules.
    """
    total_schedules = 0
    total_times = 0

    for line_code, patterns in SCHEDULE_PATTERNS.items():
        line = lines.get(line_code)
        if line is None:
            print(f"  ⚠  Line '{line_code}' not found, skipping schedules")
            continue

        # Idempotency check: skip if this line already has schedules.
        existing_count = (
            await db.execute(
                select(Schedule).where(Schedule.line_id == line.id).limit(1)
            )
        ).scalar_one_or_none()
        if existing_count:
            print(f"  → Hat {line_code} schedules already exist, skipping")
            continue

        line_schedules = 0
        line_times = 0

        for day_type, direction, times in patterns:
            name = SCHEDULE_NAME_MAP.get((day_type, direction), f"{day_type} {direction}")
            schedule = Schedule(
                line_id=line.id,
                name=f"Hat {line_code} - {name}",
                day_type=day_type,
                direction=direction,
                is_active=True,
            )
            db.add(schedule)
            await db.flush()   # need schedule.id for ScheduleTime

            for t in times:
                h, m = t.split(":")
                departure = datetime.time(int(h), int(m))
                db.add(ScheduleTime(
                    schedule_id=schedule.id,
                    departure_time=departure,
                ))

            line_schedules += 1
            line_times += len(times)

        total_schedules += line_schedules
        total_times += line_times
        print(f"  ✓ Hat {line_code}: {line_schedules} schedules, {line_times} departure times")

    await db.flush()

    if total_schedules > 0:
        print(f"  ─ Total: {total_schedules} schedules, {total_times} departure times")
