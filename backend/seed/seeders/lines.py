from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.line import Line, LineType
from app.models.stop import LineStop, Stop
from seed.data import LINES


async def seed_lines(
    db: AsyncSession,
    admin_id: uuid.UUID,
    stops: dict[str, Stop],
) -> dict[str, Line]:
    """
    Create seed lines and their ordered stops (line_stops).
    Skips any line whose code already exists.

    Returns: {code: Line}
    """
    # Load line types by code so we don't hardcode IDs.
    line_type_rows = (await db.execute(select(LineType))).scalars().all()
    line_types: dict[str, LineType] = {lt.code: lt for lt in line_type_rows}

    result: dict[str, Line] = {}
    created = 0

    for ld in LINES:
        existing = (
            await db.execute(select(Line).where(Line.code == ld["code"]))
        ).scalar_one_or_none()

        if existing:
            result[ld["code"]] = existing
            continue

        lt = line_types.get(ld["line_type_code"])
        line = Line(
            code=ld["code"],
            name=ld["name"],
            origin_label=ld["origin_label"],
            destination_label=ld["destination_label"],
            line_type_id=lt.id if lt else None,
            color_hex=ld.get("color_hex"),
            is_active=ld["is_active"],
            created_by=admin_id,
        )
        db.add(line)
        await db.flush()   # need line.id for LineStop

        # Create the ordered stop list for this line.
        for seq, (stop_code, dist_m, duration_sec) in enumerate(ld["stops"], start=1):
            stop = stops.get(stop_code)
            if stop is None:
                raise ValueError(
                    f"Stop code '{stop_code}' referenced by line '{ld['code']}' "
                    "was not found in the seeded stops. Seed stops first."
                )
            line_stop = LineStop(
                line_id=line.id,
                stop_id=stop.id,
                sequence_order=seq,
                distance_from_origin_m=dist_m,
                estimated_duration_sec=duration_sec,
            )
            db.add(line_stop)

        result[ld["code"]] = line
        stop_count = len(ld["stops"])
        print(f"  ✓ Hat {ld['code']}: {ld['origin_label']} → {ld['destination_label']}  ({stop_count} stops)")
        created += 1

    if created == 0:
        print(f"  → all {len(result)} lines already existed, skipping")

    await db.flush()
    return result
