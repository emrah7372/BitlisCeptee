from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as aioredis
from sqlalchemy import delete as sa_delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.enums import Direction, TripStatus
from app.models.line import Line
from app.models.schedule import ScheduleTime
from app.models.vehicle import (
    Vehicle,
    VehicleAssignment,
    VehicleLocation,
    VehicleTrip,
)
from app.schemas.vehicle import (
    LatestLocationResponse,
    LineActiveVehiclesResponse,
    LiveVehicleItem,
    LocationUpdateRequest,
    TripStartRequest,
    VehicleCreate,
    VehicleUpdate,
)

# ---------------------------------------------------------------------------
# Redis key helpers  (mirrors redis_client.py constants — inlined for clarity)
# ---------------------------------------------------------------------------

_VEHICLE_LATEST = "vehicle:{vid}:latest"
_LINE_ACTIVE    = "line:{lid}:active_vehicles"
_TRIP_STATE     = "trip:{tid}:state"

VEHICLE_LATEST_TTL = 7200  # 2 hours — location is considered stale after this


def _vkey(vehicle_id: uuid.UUID) -> str:
    return _VEHICLE_LATEST.format(vid=str(vehicle_id))


def _lkey(line_id: uuid.UUID) -> str:
    return _LINE_ACTIVE.format(lid=str(line_id))


def _tkey(trip_id: uuid.UUID) -> str:
    return _TRIP_STATE.format(tid=str(trip_id))


# ---------------------------------------------------------------------------
# Domain errors
# ---------------------------------------------------------------------------


class VehicleServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class VehicleNotFoundError(VehicleServiceError):
    def __init__(self) -> None:
        super().__init__("Vehicle not found.", status_code=404)


class DuplicatePlateError(VehicleServiceError):
    def __init__(self, plate: str) -> None:
        super().__init__(f"A vehicle with plate '{plate}' already exists.", status_code=409)


class DuplicateTrackerIdError(VehicleServiceError):
    def __init__(self, tracker_id: str) -> None:
        super().__init__(f"Tracker ID '{tracker_id}' is already assigned to another vehicle.", status_code=409)


class DuplicateVehicleCodeError(VehicleServiceError):
    def __init__(self, code: str) -> None:
        super().__init__(f"'{code}' kodlu başka bir araç zaten var.", status_code=409)


class InactiveVehicleError(VehicleServiceError):
    def __init__(self) -> None:
        super().__init__("Vehicle is inactive and cannot start a trip.", status_code=409)


class ActiveTripExistsError(VehicleServiceError):
    def __init__(self) -> None:
        super().__init__("Vehicle already has an active trip. End it before starting a new one.", status_code=409)


class TripNotFoundError(VehicleServiceError):
    def __init__(self) -> None:
        super().__init__("Trip not found.", status_code=404)


class TripNotActiveError(VehicleServiceError):
    def __init__(self) -> None:
        super().__init__("Trip is not active.", status_code=409)


class TripLineNotFoundError(VehicleServiceError):
    def __init__(self) -> None:
        super().__init__("Line not found or inactive.", status_code=404)


class AssignmentLineNotFoundError(VehicleServiceError):
    def __init__(self) -> None:
        super().__init__(
            "The line you picked for this vehicle doesn't exist or isn't active.",
            status_code=404,
        )


class ScheduleTimeNotFoundError(VehicleServiceError):
    def __init__(self) -> None:
        super().__init__("ScheduleTime not found.", status_code=404)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _assert_plate_unique(
    plate: str,
    db: AsyncSession,
    exclude_id: uuid.UUID | None = None,
) -> None:
    q = select(Vehicle).where(Vehicle.plate == plate.strip().upper())
    if exclude_id:
        q = q.where(Vehicle.id != exclude_id)
    if (await db.execute(q)).scalar_one_or_none():
        raise DuplicatePlateError(plate)


async def _assert_tracker_unique(
    tracker_id: str,
    db: AsyncSession,
    exclude_id: uuid.UUID | None = None,
) -> None:
    q = select(Vehicle).where(Vehicle.tracker_id == tracker_id)
    if exclude_id:
        q = q.where(Vehicle.id != exclude_id)
    if (await db.execute(q)).scalar_one_or_none():
        raise DuplicateTrackerIdError(tracker_id)


async def _assert_code_unique(
    code: str,
    db: AsyncSession,
    exclude_id: uuid.UUID | None = None,
) -> None:
    q = select(Vehicle).where(Vehicle.code == code)
    if exclude_id:
        q = q.where(Vehicle.id != exclude_id)
    if (await db.execute(q)).scalar_one_or_none():
        raise DuplicateVehicleCodeError(code)


async def _load_vehicle(vehicle_id: uuid.UUID, db: AsyncSession) -> Vehicle:
    v = (await db.execute(select(Vehicle).where(Vehicle.id == vehicle_id))).scalar_one_or_none()
    if not v:
        raise VehicleNotFoundError()
    return v


async def _validate_active_line(line_id: uuid.UUID, db: AsyncSession) -> Line:
    """Resolve a line that is non-deleted and currently active, or raise."""
    row = (
        await db.execute(
            select(Line).where(
                Line.id == line_id,
                Line.deleted_at.is_(None),
                Line.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise AssignmentLineNotFoundError()
    return row


async def _current_assignment(
    vehicle_id: uuid.UUID,
    db: AsyncSession,
) -> VehicleAssignment | None:
    """Return the open (unassigned_at IS NULL) assignment row, if any."""
    row = (
        await db.execute(
            select(VehicleAssignment).where(
                VehicleAssignment.vehicle_id == vehicle_id,
                VehicleAssignment.unassigned_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    return row


async def _unassign_vehicle(vehicle_id: uuid.UUID, db: AsyncSession) -> None:
    """Close any open assignment for this vehicle (idempotent)."""
    current = await _current_assignment(vehicle_id, db)
    if current is not None:
        current.unassigned_at = datetime.now(timezone.utc)
        await db.flush()


async def _assign_vehicle_to_line(
    vehicle_id: uuid.UUID,
    line_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """
    Point this vehicle at a line. If it was already assigned to a different
    line the previous assignment is closed; if it was already on the same
    line this is a no-op so we don't create duplicate rows.
    """
    await _validate_active_line(line_id, db)
    current = await _current_assignment(vehicle_id, db)
    if current is not None and current.line_id == line_id:
        return  # already where we want it
    if current is not None:
        current.unassigned_at = datetime.now(timezone.utc)
    db.add(VehicleAssignment(vehicle_id=vehicle_id, line_id=line_id))
    await db.flush()


async def _get_active_trip(vehicle_id: uuid.UUID, db: AsyncSession) -> VehicleTrip | None:
    result = await db.execute(
        select(VehicleTrip).where(
            VehicleTrip.vehicle_id == vehicle_id,
            VehicleTrip.status == TripStatus.active.value,
        )
    )
    return result.scalar_one_or_none()


# ---------------------------------------------------------------------------
# Redis helpers
# ---------------------------------------------------------------------------


async def _store_location_redis(
    redis: aioredis.Redis,
    vehicle_id: uuid.UUID,
    plate: str,
    lat: float,
    lng: float,
    speed: int | None,
    heading: int | None,
    trip_id: uuid.UUID | None,
    line_id: uuid.UUID | None,
    direction: str | None,
) -> str:
    """Serialize latest position to Redis. Returns the ISO timestamp used."""
    now_iso = datetime.now(timezone.utc).isoformat()
    payload: dict[str, Any] = {
        "vehicle_id": str(vehicle_id),
        "plate": plate,
        "lat": lat,
        "lng": lng,
        "speed": speed,
        "heading": heading,
        "updated_at": now_iso,
        "trip_id": str(trip_id) if trip_id else None,
        "line_id": str(line_id) if line_id else None,
        "direction": direction,
    }
    await redis.set(_vkey(vehicle_id), json.dumps(payload), ex=VEHICLE_LATEST_TTL)
    return now_iso


async def _store_trip_state(
    redis: aioredis.Redis,
    trip_id: uuid.UUID,
    vehicle_id: uuid.UUID,
    line_id: uuid.UUID,
    direction: str,
) -> None:
    payload = {
        "vehicle_id": str(vehicle_id),
        "line_id": str(line_id),
        "direction": direction,
    }
    await redis.set(_tkey(trip_id), json.dumps(payload))


async def _clear_trip_redis(
    redis: aioredis.Redis,
    trip_id: uuid.UUID,
    vehicle_id: uuid.UUID,
    line_id: uuid.UUID,
) -> None:
    """Remove trip state and vehicle from line's active set."""
    await redis.delete(_tkey(trip_id))
    await redis.srem(_lkey(line_id), str(vehicle_id))


# ---------------------------------------------------------------------------
# Vehicle CRUD
# ---------------------------------------------------------------------------


async def get_vehicle_by_id(vehicle_id: uuid.UUID, db: AsyncSession) -> Vehicle:
    return await _load_vehicle(vehicle_id, db)


async def list_vehicles(
    db: AsyncSession,
    *,
    is_active: bool | None = None,
    line_id: uuid.UUID | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Vehicle], int]:
    q = select(Vehicle)

    if is_active is not None:
        q = q.where(Vehicle.is_active.is_(is_active))

    if line_id is not None:
        # Only vehicles with an OPEN assignment to this line count as
        # "belonging" to it. An older unassigned_at=NOT NULL row must not
        # leak through, so we join on assignment + filter null.
        q = q.join(
            VehicleAssignment,
            VehicleAssignment.vehicle_id == Vehicle.id,
        ).where(
            VehicleAssignment.line_id == line_id,
            VehicleAssignment.unassigned_at.is_(None),
        )

    if search:
        pattern = f"%{search.strip()}%"
        q = q.where(
            or_(
                Vehicle.plate.ilike(pattern),
                Vehicle.model.ilike(pattern),
                Vehicle.tracker_id.ilike(pattern),
            )
        )

    total: int = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    vehicles = list(
        (await db.execute(q.order_by(Vehicle.plate).offset(skip).limit(limit))).scalars().all()
    )
    return vehicles, total


async def build_vehicle_response(
    vehicle: Vehicle,
    db: AsyncSession,
) -> dict:
    """
    Resolve a single vehicle + its current_line for API responses.

    We don't embed this into `Vehicle` as a relationship because the active
    assignment depends on a runtime predicate (`unassigned_at IS NULL`) —
    easier and cheaper to look up explicitly than to maintain a partial
    relationship. Returns a dict that VehicleResponse.model_validate can eat.
    """
    current = await _current_assignment(vehicle.id, db)
    current_line = None
    if current is not None:
        line_row = (
            await db.execute(select(Line).where(Line.id == current.line_id))
        ).scalar_one_or_none()
        if line_row is not None:
            current_line = {
                "id": line_row.id,
                "code": line_row.code,
                "name": line_row.name,
            }

    return {
        "id": vehicle.id,
        "code": vehicle.code,
        "plate": vehicle.plate,
        "model": vehicle.model,
        "capacity": vehicle.capacity,
        "tracker_id": vehicle.tracker_id,
        "vehicle_type": vehicle.vehicle_type,
        "status": vehicle.status,
        "location_source": vehicle.location_source,
        "is_active": vehicle.is_active,
        "current_line": current_line,
        "created_at": vehicle.created_at,
        "updated_at": vehicle.updated_at,
    }


async def build_vehicle_responses(
    vehicles: list[Vehicle],
    db: AsyncSession,
) -> list[dict]:
    """
    Batched version: one query per data shape regardless of how many rows.
    Avoids N+1 when the admin table renders 50 vehicles.
    """
    if not vehicles:
        return []

    vehicle_ids = [v.id for v in vehicles]
    # Open assignments for all ids in one shot
    assignments = (
        await db.execute(
            select(VehicleAssignment).where(
                VehicleAssignment.vehicle_id.in_(vehicle_ids),
                VehicleAssignment.unassigned_at.is_(None),
            )
        )
    ).scalars().all()

    by_vehicle: dict[uuid.UUID, VehicleAssignment] = {
        a.vehicle_id: a for a in assignments
    }
    line_ids = {a.line_id for a in assignments}

    lines_by_id: dict[uuid.UUID, Line] = {}
    if line_ids:
        rows = (
            await db.execute(select(Line).where(Line.id.in_(line_ids)))
        ).scalars().all()
        lines_by_id = {l.id: l for l in rows}

    out: list[dict] = []
    for v in vehicles:
        current_line = None
        a = by_vehicle.get(v.id)
        if a is not None:
            line = lines_by_id.get(a.line_id)
            if line is not None:
                current_line = {
                    "id": line.id,
                    "code": line.code,
                    "name": line.name,
                }
        out.append(
            {
                "id": v.id,
                "code": v.code,
                "plate": v.plate,
                "model": v.model,
                "capacity": v.capacity,
                "tracker_id": v.tracker_id,
                "vehicle_type": v.vehicle_type,
                "status": v.status,
                "location_source": v.location_source,
                "is_active": v.is_active,
                "current_line": current_line,
                "created_at": v.created_at,
                "updated_at": v.updated_at,
            }
        )
    return out


async def create_vehicle(data: VehicleCreate, db: AsyncSession) -> Vehicle:
    plate = data.plate.strip().upper()
    await _assert_plate_unique(plate, db)
    if data.tracker_id:
        await _assert_tracker_unique(data.tracker_id, db)
    code = data.code.strip().upper() if data.code else None
    if code:
        await _assert_code_unique(code, db)

    # Validate the line BEFORE the vehicle is created, so a bad line_id
    # doesn't leave an orphan vehicle row behind.
    if data.line_id is not None:
        await _validate_active_line(data.line_id, db)

    vehicle = Vehicle(
        code=code,
        plate=plate,
        model=data.model,
        capacity=data.capacity,
        tracker_id=data.tracker_id,
        vehicle_type=data.vehicle_type,
        status=data.status,
        location_source=data.location_source,
        is_active=True,
    )
    db.add(vehicle)
    await db.flush()
    await db.refresh(vehicle)

    if data.line_id is not None:
        await _assign_vehicle_to_line(vehicle.id, data.line_id, db)

    return vehicle


async def update_vehicle(
    vehicle_id: uuid.UUID,
    data: VehicleUpdate,
    db: AsyncSession,
) -> Vehicle:
    vehicle = await _load_vehicle(vehicle_id, db)
    updates = data.model_dump(exclude_unset=True)

    if "plate" in updates:
        new_plate = updates["plate"].strip().upper()
        await _assert_plate_unique(new_plate, db, exclude_id=vehicle_id)
        vehicle.plate = new_plate

    if "code" in updates:
        new_code = updates["code"]
        if new_code is not None:
            new_code = new_code.strip().upper() or None
            if new_code:
                await _assert_code_unique(new_code, db, exclude_id=vehicle_id)
        vehicle.code = new_code

    if "tracker_id" in updates and updates["tracker_id"] is not None:
        await _assert_tracker_unique(updates["tracker_id"], db, exclude_id=vehicle_id)
        vehicle.tracker_id = updates["tracker_id"]
    elif "tracker_id" in updates:
        vehicle.tracker_id = None  # explicit null → clear

    if "model" in updates:
        vehicle.model = updates["model"]
    if "capacity" in updates:
        vehicle.capacity = updates["capacity"]
    if "vehicle_type" in updates and updates["vehicle_type"] is not None:
        vehicle.vehicle_type = updates["vehicle_type"]
    if "status" in updates and updates["status"] is not None:
        vehicle.status = updates["status"]
    if "location_source" in updates:
        # Pass-through: callers may set 'phone'/'simulator'/'real_gps' or
        # explicitly null to clear.
        vehicle.location_source = updates["location_source"]

    # Three-valued line_id: field present + value → assign/reassign,
    # field present + null → unassign, field absent → leave as-is.
    if "line_id" in updates:
        new_line = updates["line_id"]
        if new_line is None:
            await _unassign_vehicle(vehicle_id, db)
        else:
            await _assign_vehicle_to_line(vehicle_id, new_line, db)

    await db.flush()
    await db.refresh(vehicle)
    return vehicle


async def set_vehicle_status(
    vehicle_id: uuid.UUID,
    is_active: bool,
    db: AsyncSession,
) -> Vehicle:
    vehicle = await _load_vehicle(vehicle_id, db)
    vehicle.is_active = is_active
    await db.flush()
    await db.refresh(vehicle)
    return vehicle


async def delete_vehicle(vehicle_id: uuid.UUID, db: AsyncSession) -> None:
    """
    Hard-delete a vehicle and all related rows.
    Refuses if an active trip is running on this vehicle.
    """
    vehicle = await _load_vehicle(vehicle_id, db)

    if await _get_active_trip(vehicle_id, db):
        raise VehicleServiceError(
            "Aktif seferi olan araç silinemez. Önce seferi bitirin.",
            status_code=409,
        )

    # Remove GPS history (covers vehicle_id FK with DB-level CASCADE, but doing
    # it explicitly avoids relying on driver-level cascade ordering).
    await db.execute(sa_delete(VehicleLocation).where(VehicleLocation.vehicle_id == vehicle_id))
    # Remove historical trips (locations already gone above).
    await db.execute(sa_delete(VehicleTrip).where(VehicleTrip.vehicle_id == vehicle_id))
    # Remove line assignments.
    await db.execute(sa_delete(VehicleAssignment).where(VehicleAssignment.vehicle_id == vehicle_id))
    # Finally remove the vehicle row.
    await db.delete(vehicle)
    await db.flush()


# ---------------------------------------------------------------------------
# Trip lifecycle
# ---------------------------------------------------------------------------


async def get_trip_by_id(trip_id: uuid.UUID, db: AsyncSession) -> VehicleTrip:
    result = await db.execute(
        select(VehicleTrip)
        .where(VehicleTrip.id == trip_id)
        .options(selectinload(VehicleTrip.vehicle))
    )
    trip = result.scalar_one_or_none()
    if not trip:
        raise TripNotFoundError()
    return trip


async def list_trips(
    db: AsyncSession,
    *,
    vehicle_id: uuid.UUID | None = None,
    line_id: uuid.UUID | None = None,
    status: TripStatus | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[VehicleTrip], int]:
    q = select(VehicleTrip).options(selectinload(VehicleTrip.vehicle))

    if vehicle_id is not None:
        q = q.where(VehicleTrip.vehicle_id == vehicle_id)
    if line_id is not None:
        q = q.where(VehicleTrip.line_id == line_id)
    if status is not None:
        q = q.where(VehicleTrip.status == status.value)

    total: int = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    trips = list(
        (
            await db.execute(
                q.order_by(VehicleTrip.started_at.desc()).offset(skip).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return trips, total


async def start_trip(
    vehicle_id: uuid.UUID,
    data: TripStartRequest,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> VehicleTrip:
    # 1. Validate vehicle
    vehicle = await _load_vehicle(vehicle_id, db)
    if not vehicle.is_active:
        raise InactiveVehicleError()

    # 2. No duplicate active trip
    if await _get_active_trip(vehicle_id, db):
        raise ActiveTripExistsError()

    # 3. Validate line exists and is active
    line = (
        await db.execute(
            select(Line).where(Line.id == data.line_id, Line.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if not line or not line.is_active:
        raise TripLineNotFoundError()

    # 4. Optionally validate schedule_time_id
    if data.schedule_time_id:
        st = (
            await db.execute(
                select(ScheduleTime).where(ScheduleTime.id == data.schedule_time_id)
            )
        ).scalar_one_or_none()
        if not st:
            raise ScheduleTimeNotFoundError()

    # 5. Create trip record
    trip = VehicleTrip(
        vehicle_id=vehicle_id,
        line_id=data.line_id,
        schedule_time_id=data.schedule_time_id,
        direction=data.direction.value,
        status=TripStatus.active.value,
    )
    db.add(trip)
    await db.flush()
    await db.refresh(trip)

    # 6. Update Redis
    await _store_trip_state(redis, trip.id, vehicle_id, data.line_id, data.direction.value)
    await redis.sadd(_lkey(data.line_id), str(vehicle_id))

    return trip


async def _close_trip(
    trip_id: uuid.UUID,
    new_status: TripStatus,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> VehicleTrip:
    trip = await get_trip_by_id(trip_id, db)
    if trip.status != TripStatus.active.value:
        raise TripNotActiveError()

    trip.status = new_status.value
    trip.ended_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(trip)

    await _clear_trip_redis(redis, trip.id, trip.vehicle_id, trip.line_id)
    return trip


async def end_trip(
    trip_id: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> VehicleTrip:
    return await _close_trip(trip_id, TripStatus.completed, db, redis)


async def cancel_trip(
    trip_id: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> VehicleTrip:
    return await _close_trip(trip_id, TripStatus.cancelled, db, redis)


# ---------------------------------------------------------------------------
# Live location tracking
# ---------------------------------------------------------------------------


async def update_vehicle_location(
    vehicle_id: uuid.UUID,
    data: LocationUpdateRequest,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> LatestLocationResponse:
    """
    Accept a GPS location update for a vehicle.

    Write strategy (MVP):
      - Every update → Redis latest (TTL 2h)
      - Every update → PostgreSQL vehicle_locations table
    This is practical for MVP since GPS devices typically push every 5-30 seconds.
    Rate-limit throttling can be added later if volume becomes a concern.
    """
    vehicle = await _load_vehicle(vehicle_id, db)

    # Resolve active trip (use provided trip_id or look it up)
    trip_id = data.trip_id
    line_id: uuid.UUID | None = None
    direction: str | None = None

    if trip_id:
        trip = (await db.execute(select(VehicleTrip).where(VehicleTrip.id == trip_id))).scalar_one_or_none()
        if trip and trip.status == TripStatus.active.value:
            line_id = trip.line_id
            direction = trip.direction
        else:
            trip_id = None  # provided trip_id is stale — ignore
    else:
        active_trip = await _get_active_trip(vehicle_id, db)
        if active_trip:
            trip_id = active_trip.id
            line_id = active_trip.line_id
            direction = active_trip.direction

    # If still no line (no active trip) fall back to the vehicle's current
    # line assignment so the live map shows the bus even without a formal trip.
    if line_id is None:
        assignment = await _current_assignment(vehicle_id, db)
        if assignment is not None:
            line_id = assignment.line_id

    # 1. Store latest in Redis
    updated_at = await _store_location_redis(
        redis,
        vehicle_id=vehicle_id,
        plate=vehicle.plate,
        lat=data.latitude,
        lng=data.longitude,
        speed=data.speed_kmh,
        heading=data.heading,
        trip_id=trip_id,
        line_id=line_id,
        direction=direction,
    )

    # If there's an active trip ensure vehicle is in the line's active set
    if line_id:
        await redis.sadd(_lkey(line_id), str(vehicle_id))
        # Refresh trip state TTL not needed (no TTL on trip state)

    # 2. Persist to PostgreSQL
    loc = VehicleLocation(
        vehicle_id=vehicle_id,
        trip_id=trip_id,
        latitude=data.latitude,
        longitude=data.longitude,
        speed_kmh=data.speed_kmh,
        heading=data.heading,
    )
    db.add(loc)
    await db.flush()

    # 3. Keep the paired device row in sync so the admin Canlı Takip page
    #    shows "Canlı" status regardless of which endpoint pushed the location.
    from app.models.device import Device as _Device
    paired_device = (
        await db.execute(
            select(_Device).where(
                _Device.vehicle_id == vehicle_id,
                _Device.is_active.is_(True),
            ).limit(1)
        )
    ).scalar_one_or_none()
    if paired_device is not None:
        now = datetime.now(timezone.utc)
        paired_device.last_seen_at = now
        paired_device.last_latitude = data.latitude
        paired_device.last_longitude = data.longitude

    return LatestLocationResponse(
        vehicle_id=vehicle_id,
        plate=vehicle.plate,
        latitude=data.latitude,
        longitude=data.longitude,
        speed_kmh=data.speed_kmh,
        heading=data.heading,
        updated_at=updated_at,
        trip_id=trip_id,
        line_id=line_id,
        direction=direction,
    )


async def get_latest_location(
    vehicle_id: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> LatestLocationResponse:
    """
    Return the latest known position from Redis.
    Falls back to None-filled response if vehicle has never broadcast a location.
    """
    # Validate vehicle exists
    vehicle = await _load_vehicle(vehicle_id, db)

    raw = await redis.get(_vkey(vehicle_id))
    if not raw:
        return LatestLocationResponse(
            vehicle_id=vehicle_id,
            plate=vehicle.plate,
            latitude=0.0,
            longitude=0.0,
            speed_kmh=None,
            heading=None,
            updated_at="",
            trip_id=None,
            line_id=None,
            direction=None,
        )

    data = json.loads(raw)
    return LatestLocationResponse(
        vehicle_id=uuid.UUID(data["vehicle_id"]),
        plate=data["plate"],
        latitude=float(data["lat"]),
        longitude=float(data["lng"]),
        speed_kmh=data.get("speed"),
        heading=data.get("heading"),
        updated_at=data["updated_at"],
        trip_id=uuid.UUID(data["trip_id"]) if data.get("trip_id") else None,
        line_id=uuid.UUID(data["line_id"]) if data.get("line_id") else None,
        direction=data.get("direction"),
    )


async def get_line_live_vehicles(
    line_id: uuid.UUID,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> LineActiveVehiclesResponse:
    """
    Build the live-tracking payload for a line.
    1. Read active vehicle_ids from Redis SET
    2. For each vehicle_id, read latest location JSON from Redis
    3. Vehicles with stale/missing location data are silently excluded
    """
    # Validate line exists
    line = (
        await db.execute(
            select(Line).where(Line.id == line_id, Line.deleted_at.is_(None), Line.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if not line:
        raise TripLineNotFoundError()

    vehicle_ids_raw: set[str] = await redis.smembers(_lkey(line_id))

    if not vehicle_ids_raw:
        return LineActiveVehiclesResponse(line_id=line_id, count=0, vehicles=[])

    items: list[LiveVehicleItem] = []
    stale_ids: list[str] = []

    for vid_str in vehicle_ids_raw:
        raw = await redis.get(_VEHICLE_LATEST.format(vid=vid_str))
        if not raw:
            # Location TTL expired — vehicle is no longer broadcasting
            stale_ids.append(vid_str)
            continue

        d = json.loads(raw)
        # Only include vehicles whose location reports this line
        if d.get("line_id") != str(line_id):
            continue

        items.append(
            LiveVehicleItem(
                vehicle_id=uuid.UUID(d["vehicle_id"]),
                plate=d["plate"],
                line_id=uuid.UUID(d["line_id"]),
                direction=d["direction"] or "forward",
                latitude=float(d["lat"]),
                longitude=float(d["lng"]),
                speed_kmh=d.get("speed"),
                heading=d.get("heading"),
                updated_at=d["updated_at"],
            )
        )

    # Clean up stale entries from the active set
    if stale_ids:
        await redis.srem(_lkey(line_id), *stale_ids)

    return LineActiveVehiclesResponse(line_id=line_id, count=len(items), vehicles=items)
