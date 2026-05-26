from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.line import Line
from app.models.vehicle import Vehicle, VehicleAssignment
from seed.data import VEHICLES


async def seed_vehicles(
    db: AsyncSession,
    lines: dict[str, Line],
    admin_id: uuid.UUID,
) -> list[Vehicle]:
    """
    Create seed vehicles and assign each to its designated line.
    Skips any vehicle whose plate already exists.
    """
    result: list[Vehicle] = []
    created = 0
    assigned = 0

    for vd in VEHICLES:
        existing = (
            await db.execute(select(Vehicle).where(Vehicle.plate == vd["plate"]))
        ).scalar_one_or_none()

        if existing:
            result.append(existing)
            continue

        vehicle = Vehicle(
            plate=vd["plate"],
            model=vd["model"],
            capacity=vd["capacity"],
            tracker_id=vd["tracker_id"],
            is_active=vd["is_active"],
        )
        db.add(vehicle)
        await db.flush()

        # Assign to the designated line (creates a VehicleAssignment record).
        line = lines.get(vd["assignment_line_code"])
        if line:
            db.add(VehicleAssignment(
                vehicle_id=vehicle.id,
                line_id=line.id,
                assigned_by=admin_id,
            ))
            assigned += 1

        result.append(vehicle)
        created += 1

    await db.flush()
    print(f"  ✓ {created} vehicles created, {assigned} line assignments")
    return result
