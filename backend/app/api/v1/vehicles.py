from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

import redis.asyncio as aioredis

from app.api.deps import require_admin
from app.database import get_db
from app.enums import TripStatus
from app.models.user import User
from app.redis_client import get_redis
from app.schemas.common import PaginatedResponse, StatusUpdateRequest
from app.schemas.vehicle import (
    LatestLocationResponse,
    LineActiveVehiclesResponse,
    LocationUpdateRequest,
    TripResponse,
    TripStartRequest,
    TripWithVehicleResponse,
    VehicleCreate,
    VehicleResponse,
    VehicleUpdate,
)
from app.services.vehicle_service import (
    VehicleServiceError,
    build_vehicle_response,
    build_vehicle_responses,
    cancel_trip,
    create_vehicle,
    delete_vehicle,
    end_trip,
    get_latest_location,
    get_line_live_vehicles,
    get_trip_by_id,
    get_vehicle_by_id,
    list_trips,
    list_vehicles,
    set_vehicle_status,
    start_trip,
    update_vehicle,
    update_vehicle_location,
)

router = APIRouter()


def _raise(exc: VehicleServiceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


# mypy/pyright: _raise() always raises, never returns — callers satisfy return types


def _trip_response(trip) -> TripResponse:
    return TripResponse(
        id=trip.id,
        vehicle_id=trip.vehicle_id,
        line_id=trip.line_id,
        schedule_time_id=trip.schedule_time_id,
        direction=trip.direction,
        status=trip.status,
        started_at=trip.started_at,
        ended_at=trip.ended_at,
    )


def _trip_with_vehicle(trip) -> TripWithVehicleResponse:
    return TripWithVehicleResponse(
        id=trip.id,
        vehicle_id=trip.vehicle_id,
        line_id=trip.line_id,
        schedule_time_id=trip.schedule_time_id,
        direction=trip.direction,
        status=trip.status,
        started_at=trip.started_at,
        ended_at=trip.ended_at,
        plate=trip.vehicle.plate if trip.vehicle else "",
    )


# ===========================================================================
# Public / Mobile endpoints  (no auth required)
# ===========================================================================


@router.get(
    "/lines/{line_id}/live",
    response_model=LineActiveVehiclesResponse,
    tags=["Public — Live Tracking"],
    summary="Get live vehicle positions on a line (Flutter route detail screen)",
)
async def public_line_live(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
) -> LineActiveVehiclesResponse:
    """
    Returns all vehicles currently broadcasting on this line with their
    latest GPS coordinates. Stale entries (no update for >2h) are auto-cleaned.
    """
    try:
        return await get_line_live_vehicles(line_id, db, redis)
    except VehicleServiceError as exc:
        _raise(exc)


@router.get(
    "/vehicles/{vehicle_id}/location",
    response_model=LatestLocationResponse,
    tags=["Public — Live Tracking"],
    summary="Get the latest known location of a vehicle",
)
async def public_vehicle_location(
    vehicle_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
) -> LatestLocationResponse:
    try:
        return await get_latest_location(vehicle_id, db, redis)
    except VehicleServiceError as exc:
        _raise(exc)


# ===========================================================================
# Location push endpoint
# NOTE: In production this would use tracker device auth (API key / tracker_id).
#       For MVP it is admin-protected to keep the auth layer simple.
# ===========================================================================


@router.post(
    "/vehicles/{vehicle_id}/location",
    response_model=LatestLocationResponse,
    tags=["Tracker — Location Push"],
    summary="Push a GPS location update for a vehicle (admin-protected, MVP)",
)
async def push_vehicle_location(
    vehicle_id: uuid.UUID,
    data: LocationUpdateRequest,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> LatestLocationResponse:
    """
    Accepts a real-time GPS ping for the given vehicle.
    - Writes latest position to Redis (TTL 2h)
    - Persists a location snapshot to PostgreSQL
    """
    try:
        return await update_vehicle_location(vehicle_id, data, db, redis)
    except VehicleServiceError as exc:
        _raise(exc)


# ===========================================================================
# Admin — Vehicle management
# ===========================================================================


@router.get(
    "/admin/vehicles",
    response_model=PaginatedResponse[VehicleResponse],
    tags=["Admin — Vehicles"],
    summary="[Admin] List vehicles with optional filters",
)
async def admin_list_vehicles(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    is_active: Annotated[bool | None, Query(description="Filter by active status")] = None,
    line_id: Annotated[
        uuid.UUID | None,
        Query(description="Return only vehicles currently assigned to this line"),
    ] = None,
    search: Annotated[str | None, Query(description="Search in plate, model, tracker_id")] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PaginatedResponse[VehicleResponse]:
    vehicles, total = await list_vehicles(
        db,
        is_active=is_active,
        line_id=line_id,
        search=search,
        skip=skip,
        limit=limit,
    )
    payload = await build_vehicle_responses(vehicles, db)
    return PaginatedResponse(
        items=[VehicleResponse.model_validate(p) for p in payload],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/admin/vehicles",
    response_model=VehicleResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Vehicles"],
    summary="[Admin] Register a new vehicle",
)
async def admin_create_vehicle(
    data: VehicleCreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> VehicleResponse:
    try:
        vehicle = await create_vehicle(data, db)
        return VehicleResponse.model_validate(
            await build_vehicle_response(vehicle, db)
        )
    except VehicleServiceError as exc:
        _raise(exc)


@router.get(
    "/admin/vehicles/{vehicle_id}",
    response_model=VehicleResponse,
    tags=["Admin — Vehicles"],
    summary="[Admin] Get vehicle detail",
)
async def admin_get_vehicle(
    vehicle_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> VehicleResponse:
    try:
        vehicle = await get_vehicle_by_id(vehicle_id, db)
        return VehicleResponse.model_validate(
            await build_vehicle_response(vehicle, db)
        )
    except VehicleServiceError as exc:
        _raise(exc)


@router.put(
    "/admin/vehicles/{vehicle_id}",
    response_model=VehicleResponse,
    tags=["Admin — Vehicles"],
    summary="[Admin] Update vehicle fields",
)
async def admin_update_vehicle(
    vehicle_id: uuid.UUID,
    data: VehicleUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> VehicleResponse:
    try:
        vehicle = await update_vehicle(vehicle_id, data, db)
        return VehicleResponse.model_validate(
            await build_vehicle_response(vehicle, db)
        )
    except VehicleServiceError as exc:
        _raise(exc)


@router.delete(
    "/admin/vehicles/{vehicle_id}",
    status_code=status.HTTP_200_OK,
    tags=["Admin — Vehicles"],
    summary="[Admin] Delete a vehicle permanently",
)
async def admin_delete_vehicle(
    vehicle_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    """
    Permanently removes a vehicle and all its assignments and trip history.
    Returns 409 if the vehicle currently has an active trip.
    """
    try:
        await delete_vehicle(vehicle_id, db)
        return {"ok": True}
    except VehicleServiceError as exc:
        _raise(exc)


@router.patch(
    "/admin/vehicles/{vehicle_id}/status",
    response_model=VehicleResponse,
    tags=["Admin — Vehicles"],
    summary="[Admin] Activate or deactivate a vehicle",
)
async def admin_set_vehicle_status(
    vehicle_id: uuid.UUID,
    data: StatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> VehicleResponse:
    try:
        vehicle = await set_vehicle_status(vehicle_id, is_active=data.is_active, db=db)
        return VehicleResponse.model_validate(
            await build_vehicle_response(vehicle, db)
        )
    except VehicleServiceError as exc:
        _raise(exc)


# ===========================================================================
# Admin — Trip lifecycle
# ===========================================================================


@router.get(
    "/admin/trips",
    response_model=PaginatedResponse[TripWithVehicleResponse],
    tags=["Admin — Trips"],
    summary="[Admin] List trips with optional filters",
)
async def admin_list_trips(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    vehicle_id: Annotated[uuid.UUID | None, Query(description="Filter by vehicle")] = None,
    line_id: Annotated[uuid.UUID | None, Query(description="Filter by line")] = None,
    trip_status: Annotated[TripStatus | None, Query(alias="status", description="active | completed | cancelled")] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PaginatedResponse[TripWithVehicleResponse]:
    trips, total = await list_trips(
        db,
        vehicle_id=vehicle_id,
        line_id=line_id,
        status=trip_status,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(
        items=[_trip_with_vehicle(t) for t in trips],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/admin/trips/{trip_id}",
    response_model=TripWithVehicleResponse,
    tags=["Admin — Trips"],
    summary="[Admin] Get trip detail",
)
async def admin_get_trip(
    trip_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> TripWithVehicleResponse:
    try:
        trip = await get_trip_by_id(trip_id, db)
        return _trip_with_vehicle(trip)
    except VehicleServiceError as exc:
        _raise(exc)


@router.post(
    "/admin/vehicles/{vehicle_id}/trips",
    response_model=TripResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Trips"],
    summary="[Admin] Start a trip for a vehicle on a line",
)
async def admin_start_trip(
    vehicle_id: uuid.UUID,
    data: TripStartRequest,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> TripResponse:
    """
    Starts an active trip session. Rules:
    - Vehicle must be active
    - Vehicle must have no other active trip
    - Line must be active
    - schedule_time_id is optional
    """
    try:
        trip = await start_trip(vehicle_id, data, db, redis)
        return _trip_response(trip)
    except VehicleServiceError as exc:
        _raise(exc)


@router.patch(
    "/admin/trips/{trip_id}/end",
    response_model=TripResponse,
    tags=["Admin — Trips"],
    summary="[Admin] End (complete) an active trip",
)
async def admin_end_trip(
    trip_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> TripResponse:
    try:
        trip = await end_trip(trip_id, db, redis)
        return _trip_response(trip)
    except VehicleServiceError as exc:
        _raise(exc)


@router.patch(
    "/admin/trips/{trip_id}/cancel",
    response_model=TripResponse,
    tags=["Admin — Trips"],
    summary="[Admin] Cancel an active trip",
)
async def admin_cancel_trip(
    trip_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> TripResponse:
    try:
        trip = await cancel_trip(trip_id, db, redis)
        return _trip_response(trip)
    except VehicleServiceError as exc:
        _raise(exc)


# ===========================================================================
# Admin — Operational monitoring
# ===========================================================================


@router.get(
    "/admin/lines/{line_id}/active",
    response_model=LineActiveVehiclesResponse,
    tags=["Admin — Operations"],
    summary="[Admin] Inspect active vehicles on a line (operational dashboard)",
)
async def admin_line_active_vehicles(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> LineActiveVehiclesResponse:
    """
    Same data as the public live endpoint but behind admin auth.
    Shows all active vehicles on the line including their latest positions.
    """
    try:
        return await get_line_live_vehicles(line_id, db, redis)
    except VehicleServiceError as exc:
        _raise(exc)


@router.get(
    "/admin/vehicles/{vehicle_id}/location",
    response_model=LatestLocationResponse,
    tags=["Admin — Operations"],
    summary="[Admin] Get the last known location of a vehicle",
)
async def admin_vehicle_location(
    vehicle_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> LatestLocationResponse:
    try:
        return await get_latest_location(vehicle_id, db, redis)
    except VehicleServiceError as exc:
        _raise(exc)
