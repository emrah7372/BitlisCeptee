from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import hash_token
from app.models.device import Device
from app.models.vehicle import Vehicle
from app.schemas.device import DeviceCreate, DeviceHeartbeatRequest, DeviceUpdate
from app.schemas.vehicle import LocationUpdateRequest

# ---------------------------------------------------------------------------
# Token format
# ---------------------------------------------------------------------------
#
# Bearer token shape: "btx_<43 url-safe chars>". The "btx_" prefix is a
# visual marker that lets operators recognise the token at a glance and
# also lets a future API gateway route auth headers cheaply. The 43 chars
# are 32 bytes of urandom rendered as urlsafe-base64.
#
# We display the first 8 chars (which is "btx_" + 4 random) in the admin
# UI. That's enough entropy to disambiguate devices visually without
# leaking enough material to brute-force the rest.

TOKEN_PREFIX_TAG = "btx_"
TOKEN_PUBLIC_PREFIX_LEN = 8  # "btx_" + 4 random chars


def _generate_device_token() -> tuple[str, str, str]:
    """
    Returns (raw_token, token_hash, token_prefix). Raw token is shown to
    the operator exactly once; only the hash + prefix are persisted.
    """
    raw = TOKEN_PREFIX_TAG + secrets.token_urlsafe(32)
    return raw, hash_token(raw), raw[:TOKEN_PUBLIC_PREFIX_LEN]


# ---------------------------------------------------------------------------
# Domain errors
# ---------------------------------------------------------------------------


class DeviceServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class DeviceNotFoundError(DeviceServiceError):
    def __init__(self) -> None:
        super().__init__("Cihaz bulunamadı.", status_code=404)


class DeviceVehicleNotFoundError(DeviceServiceError):
    def __init__(self) -> None:
        super().__init__(
            "Eşleştirilmek istenen araç bulunamadı veya pasif.",
            status_code=404,
        )


class DeviceUnpairedError(DeviceServiceError):
    def __init__(self) -> None:
        super().__init__(
            "Cihaz herhangi bir araç ile eşleşmemiş — heartbeat reddedildi.",
            status_code=409,
        )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _assert_vehicle_exists(db: AsyncSession, vehicle_id: uuid.UUID) -> None:
    """Reject pairing with a vehicle that doesn't exist or is system-disabled."""
    res = await db.execute(
        select(Vehicle).where(Vehicle.id == vehicle_id, Vehicle.is_active.is_(True))
    )
    if res.scalar_one_or_none() is None:
        raise DeviceVehicleNotFoundError()


def _build_device_response(device: Device) -> dict[str, Any]:
    """
    Hand-build the response dict so the embedded vehicle ref reflects the
    eagerly-loaded relationship without a second query.
    """
    return {
        "id": device.id,
        "name": device.name,
        "device_type": device.device_type,
        "token_prefix": device.token_prefix,
        "is_active": device.is_active,
        "last_seen_at": device.last_seen_at,
        "last_latitude": float(device.last_latitude) if device.last_latitude is not None else None,
        "last_longitude": float(device.last_longitude) if device.last_longitude is not None else None,
        "last_trip_id": device.last_trip_id,
        "vehicle": (
            {
                "id": device.vehicle.id,
                "code": device.vehicle.code,
                "plate": device.vehicle.plate,
            }
            if device.vehicle is not None
            else None
        ),
        "created_at": device.created_at,
        "updated_at": device.updated_at,
    }


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


async def create_device(
    db: AsyncSession, payload: DeviceCreate
) -> tuple[Device, str]:
    """
    Create a new device + issue its first token. Returns the persisted row
    and the **raw** token. Caller must surface the raw token exactly once
    in the response and never log it.
    """
    if payload.vehicle_id is not None:
        await _assert_vehicle_exists(db, payload.vehicle_id)

    raw, token_h, prefix = _generate_device_token()
    device = Device(
        name=payload.name.strip(),
        device_type=payload.device_type,
        vehicle_id=payload.vehicle_id,
        token_hash=token_h,
        token_prefix=prefix,
    )
    db.add(device)
    await db.commit()
    await db.refresh(device, attribute_names=["vehicle"])
    return device, raw


async def list_devices(
    db: AsyncSession,
    *,
    vehicle_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Device], int]:
    """
    Paginated listing for the admin Devices page. Returns (rows, total).
    """
    from sqlalchemy import func as sa_func

    base = select(Device).options(selectinload(Device.vehicle))
    count_base = select(sa_func.count(Device.id))

    if vehicle_id is not None:
        base = base.where(Device.vehicle_id == vehicle_id)
        count_base = count_base.where(Device.vehicle_id == vehicle_id)
    if is_active is not None:
        base = base.where(Device.is_active.is_(is_active))
        count_base = count_base.where(Device.is_active.is_(is_active))

    base = base.order_by(Device.created_at.desc()).offset(skip).limit(limit)

    res = await db.execute(base)
    rows = list(res.scalars().all())
    total = (await db.execute(count_base)).scalar_one()
    return rows, int(total)


async def get_device(db: AsyncSession, device_id: uuid.UUID) -> Device:
    res = await db.execute(
        select(Device)
        .options(selectinload(Device.vehicle))
        .where(Device.id == device_id)
    )
    device = res.scalar_one_or_none()
    if device is None:
        raise DeviceNotFoundError()
    return device


async def update_device(
    db: AsyncSession, device_id: uuid.UUID, payload: DeviceUpdate
) -> Device:
    device = await get_device(db, device_id)

    # Pydantic can't distinguish "missing" from "null" for vehicle_id, so
    # callers should dump with exclude_unset=True. We rely on that here.
    data = payload.model_dump(exclude_unset=True)

    if "vehicle_id" in data and data["vehicle_id"] is not None:
        await _assert_vehicle_exists(db, data["vehicle_id"])

    for field, value in data.items():
        setattr(device, field, value)

    await db.commit()
    await db.refresh(device, attribute_names=["vehicle"])
    return device


async def delete_device(db: AsyncSession, device_id: uuid.UUID) -> None:
    device = await get_device(db, device_id)
    await db.delete(device)
    await db.commit()


async def rotate_device_token(
    db: AsyncSession, device_id: uuid.UUID
) -> tuple[Device, str]:
    """
    Issue a fresh token for an existing device. The old hash is overwritten
    so the previous token immediately stops authenticating heartbeats.
    """
    device = await get_device(db, device_id)
    raw, token_h, prefix = _generate_device_token()
    device.token_hash = token_h
    device.token_prefix = prefix
    await db.commit()
    await db.refresh(device, attribute_names=["vehicle"])
    return device, raw


# ---------------------------------------------------------------------------
# Heartbeat — device-side write path
# ---------------------------------------------------------------------------


async def record_device_heartbeat(
    db: AsyncSession,
    redis: aioredis.Redis,
    device: Device,
    payload: DeviceHeartbeatRequest,
) -> dict[str, Any]:
    """
    Process a single GPS sample from a paired device.

    Pipeline (delegates to vehicle_service for the actual fan-out):
      1. Refuse heartbeats from unpaired devices — there's no vehicle to
         attribute the position to and the live map would silently swallow
         them.
      2. Forward to `update_vehicle_location` so the existing Redis +
         Postgres write paths handle storage and active-trip resolution.
      3. Stamp the device row with last_seen_at + position so the admin
         devices table can show staleness without hitting Redis.

    Returns a dict ready to be serialised as DeviceHeartbeatResponse.
    """
    # Imported lazily to avoid the import cycle vehicle_service ↔ device_service
    # that would otherwise show up if we re-export anything from this module.
    from app.services.vehicle_service import update_vehicle_location

    if device.vehicle_id is None:
        raise DeviceUnpairedError()

    location_update = LocationUpdateRequest(
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
        heading=payload.heading,
        # trip_id is left None — the vehicle service will resolve the
        # active trip on the paired vehicle, if any.
        trip_id=None,
    )

    result = await update_vehicle_location(
        device.vehicle_id, location_update, db, redis
    )

    # Stamp the device row. We do this *after* the vehicle write succeeded
    # so a transient Postgres failure on the location_history insert
    # doesn't leave the device looking healthy.
    now = datetime.now(timezone.utc)
    device.last_seen_at = now
    device.last_latitude = payload.latitude
    device.last_longitude = payload.longitude
    device.last_trip_id = result.trip_id
    await db.commit()

    return {
        "accepted": True,
        "vehicle_id": device.vehicle_id,
        "trip_id": result.trip_id,
        "line_id": result.line_id,
        "direction": result.direction,
        "server_time": now,
    }
