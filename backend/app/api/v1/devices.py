from __future__ import annotations

import uuid
from datetime import datetime, timezone

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.api.device_deps import get_current_device
from app.database import get_db
from app.models.device import Device
from app.models.user import User
from app.redis_client import get_redis
from app.schemas.common import PaginatedResponse
from app.schemas.device import (
    DeviceCreate,
    DeviceCreatedResponse,
    DeviceHeartbeatRequest,
    DeviceHeartbeatResponse,
    DeviceLineRef,
    DeviceMeResponse,
    DeviceResponse,
    DeviceTokenRotateResponse,
    DeviceUpdate,
    DeviceVehicleRef,
)
from app.services.device_service import (
    DeviceServiceError,
    _build_device_response,
    create_device,
    delete_device,
    get_device,
    list_devices,
    record_device_heartbeat,
    rotate_device_token,
    update_device,
)

router = APIRouter(prefix="/admin/devices", tags=["Admin — Devices"])

# Device-side endpoints live on a separate router so the OpenAPI grouping
# stays intuitive — admins manage at /admin/devices, devices report at
# /devices/heartbeat and /devices/me.
device_router = APIRouter(prefix="/devices", tags=["Device — Live Tracking"])


def _raise(exc: DeviceServiceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


@router.post(
    "",
    response_model=DeviceCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new device + issue its first token",
)
async def admin_create_device(
    payload: DeviceCreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> DeviceCreatedResponse:
    """
    The raw token is returned exactly once — show it in a copy-once modal
    on the admin and never expose it again. After this response only the
    8-char prefix remains visible to operators.
    """
    try:
        device, raw_token = await create_device(db, payload)
    except DeviceServiceError as exc:
        _raise(exc)
    return DeviceCreatedResponse(
        **_build_device_response(device),
        token=raw_token,
    )


@router.get(
    "",
    response_model=PaginatedResponse[DeviceResponse],
    summary="List devices",
)
async def admin_list_devices(
    vehicle_id: uuid.UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> PaginatedResponse[DeviceResponse]:
    rows, total = await list_devices(
        db,
        vehicle_id=vehicle_id,
        is_active=is_active,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse[DeviceResponse](
        items=[DeviceResponse(**_build_device_response(r)) for r in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    summary="Get a single device",
)
async def admin_get_device(
    device_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> DeviceResponse:
    try:
        device = await get_device(db, device_id)
    except DeviceServiceError as exc:
        _raise(exc)
    return DeviceResponse(**_build_device_response(device))


@router.patch(
    "/{device_id}",
    response_model=DeviceResponse,
    summary="Update a device's name / pairing / active flag",
)
async def admin_update_device(
    device_id: uuid.UUID,
    payload: DeviceUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> DeviceResponse:
    try:
        device = await update_device(db, device_id, payload)
    except DeviceServiceError as exc:
        _raise(exc)
    return DeviceResponse(**_build_device_response(device))


@router.delete(
    "/{device_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a device permanently",
)
async def admin_delete_device(
    device_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    try:
        await delete_device(db, device_id)
    except DeviceServiceError as exc:
        _raise(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{device_id}/rotate",
    response_model=DeviceTokenRotateResponse,
    summary="Rotate the device's bearer token",
)
async def admin_rotate_device_token(
    device_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> DeviceTokenRotateResponse:
    """
    Replaces the stored token hash with a fresh one. The previous token
    immediately stops authenticating heartbeats. Use when a device is
    re-issued to a different driver or the operator suspects leakage.
    """
    try:
        device, raw_token = await rotate_device_token(db, device_id)
    except DeviceServiceError as exc:
        _raise(exc)
    return DeviceTokenRotateResponse(
        id=device.id,
        token=raw_token,
        token_prefix=device.token_prefix,
    )


# ---------------------------------------------------------------------------
# Device-side endpoints — authenticated via DeviceToken bearer
# ---------------------------------------------------------------------------


@device_router.post(
    "/heartbeat",
    response_model=DeviceHeartbeatResponse,
    summary="Push a single GPS sample (device → server)",
)
async def device_heartbeat(
    payload: DeviceHeartbeatRequest,
    device: Device = Depends(get_current_device),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
) -> DeviceHeartbeatResponse:
    """
    Driver phones / GPS trackers call this on a 5-30 second cadence. The
    paired vehicle's live position is updated server-side; the device row
    gets a `last_seen_at` stamp so the admin Devices page can flag silent
    feeds. If an active trip exists on the paired vehicle the location is
    automatically associated with it.
    """
    try:
        result = await record_device_heartbeat(db, redis, device, payload)
    except DeviceServiceError as exc:
        _raise(exc)
    return DeviceHeartbeatResponse(**result)


@device_router.get(
    "/me",
    response_model=DeviceMeResponse,
    summary="Connection check — verify the device token + read pairing",
)
async def device_me(
    device: Device = Depends(get_current_device),
    db: AsyncSession = Depends(get_db),
) -> DeviceMeResponse:
    """
    Lightweight self-introspection for the driver app's connection-check
    screen. Returns vehicle pairing + current line assignment so the driver
    app can display plate and route without a second request.
    """
    from sqlalchemy.orm import selectinload as _sil
    from app.models.vehicle import VehicleAssignment

    current_line = None
    if device.vehicle_id is not None:
        res = await db.execute(
            select(VehicleAssignment)
            .options(_sil(VehicleAssignment.line))
            .where(
                VehicleAssignment.vehicle_id == device.vehicle_id,
                VehicleAssignment.unassigned_at.is_(None),
            )
            .order_by(VehicleAssignment.assigned_at.desc())
            .limit(1)
        )
        assignment = res.scalar_one_or_none()
        if assignment is not None and assignment.line is not None:
            current_line = DeviceLineRef(
                id=assignment.line.id,
                code=assignment.line.code,
                name=assignment.line.name,
            )

    return DeviceMeResponse(
        id=device.id,
        name=device.name,
        device_type=device.device_type,
        is_active=device.is_active,
        vehicle=(
            DeviceVehicleRef(
                id=device.vehicle.id,
                code=device.vehicle.code,
                plate=device.vehicle.plate,
            )
            if device.vehicle is not None
            else None
        ),
        current_line=current_line,
        last_seen_at=device.last_seen_at,
        server_time=datetime.now(timezone.utc),
    )
