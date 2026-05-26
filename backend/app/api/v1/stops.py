from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, StatusUpdateRequest
from app.schemas.stop import StopCreate, StopResponse, StopUpdate
from app.services.stop_service import (
    StopServiceError,
    create_stop,
    get_stop_by_id,
    list_stops,
    set_stop_status,
    soft_delete_stop,
    update_stop,
)

router = APIRouter()


def _raise(exc: StopServiceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


# ===========================================================================
# Public / Mobile endpoints  (no auth required)
# ===========================================================================


@router.get(
    "/stops",
    response_model=PaginatedResponse[StopResponse],
    tags=["Public — Stops"],
    summary="List active stops (mobile / public)",
)
async def public_list_stops(
    db: AsyncSession = Depends(get_db),
    terminal_only: Annotated[bool | None, Query(description="true = only major terminals")] = None,
    scope: Annotated[
        str | None,
        Query(
            description="Filter by coverage scope: 'city' or 'intercity'",
            pattern="^(city|intercity)$",
        ),
    ] = None,
    line_id: Annotated[
        uuid.UUID | None,
        Query(description="Return only stops that belong to this line's route"),
    ] = None,
    search: Annotated[str | None, Query(description="Search by name or code")] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> PaginatedResponse[StopResponse]:
    """
    Returns only active, non-deleted stops.
    Designed for the Flutter mobile app stop picker and map views.
    When `line_id` is set, stops are returned in route-sequence order.
    """
    stops, total = await list_stops(
        db,
        skip=skip,
        limit=limit,
        is_active=True,
        is_terminal=terminal_only,
        scope=scope,
        line_id=line_id,
        search=search,
    )
    return PaginatedResponse(
        items=[StopResponse.model_validate(s) for s in stops],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/stops/{stop_id}",
    response_model=StopResponse,
    tags=["Public — Stops"],
    summary="Get stop detail (mobile / public)",
)
async def public_get_stop(
    stop_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> StopResponse:
    """Returns 404 for inactive or deleted stops."""
    try:
        stop = await get_stop_by_id(stop_id, db, include_inactive=False)
        return StopResponse.model_validate(stop)
    except StopServiceError as exc:
        _raise(exc)


# ===========================================================================
# Admin endpoints  (require_admin)
# ===========================================================================


@router.get(
    "/admin/stops",
    response_model=PaginatedResponse[StopResponse],
    tags=["Admin — Stops"],
    summary="[Admin] List all stops including inactive",
)
async def admin_list_stops(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    is_active: Annotated[bool | None, Query()] = None,
    terminal_only: Annotated[bool | None, Query()] = None,
    scope: Annotated[
        str | None,
        Query(
            description="Filter by coverage scope: 'city' or 'intercity'",
            pattern="^(city|intercity)$",
        ),
    ] = None,
    line_id: Annotated[
        uuid.UUID | None,
        Query(description="Return only stops that belong to this line's route"),
    ] = None,
    search: Annotated[str | None, Query()] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> PaginatedResponse[StopResponse]:
    stops, total = await list_stops(
        db,
        skip=skip,
        limit=limit,
        is_active=is_active,
        is_terminal=terminal_only,
        scope=scope,
        line_id=line_id,
        search=search,
    )
    return PaginatedResponse(
        items=[StopResponse.model_validate(s) for s in stops],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/admin/stops",
    response_model=StopResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Stops"],
    summary="[Admin] Create a new stop",
)
async def admin_create_stop(
    data: StopCreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> StopResponse:
    try:
        stop = await create_stop(data, db)
        return StopResponse.model_validate(stop)
    except StopServiceError as exc:
        _raise(exc)


@router.get(
    "/admin/stops/{stop_id}",
    response_model=StopResponse,
    tags=["Admin — Stops"],
    summary="[Admin] Get stop detail including inactive",
)
async def admin_get_stop(
    stop_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> StopResponse:
    try:
        stop = await get_stop_by_id(stop_id, db, include_inactive=True)
        return StopResponse.model_validate(stop)
    except StopServiceError as exc:
        _raise(exc)


@router.put(
    "/admin/stops/{stop_id}",
    response_model=StopResponse,
    tags=["Admin — Stops"],
    summary="[Admin] Update stop fields",
)
async def admin_update_stop(
    stop_id: uuid.UUID,
    data: StopUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> StopResponse:
    try:
        stop = await update_stop(stop_id, data, db)
        return StopResponse.model_validate(stop)
    except StopServiceError as exc:
        _raise(exc)


@router.patch(
    "/admin/stops/{stop_id}/status",
    response_model=StopResponse,
    tags=["Admin — Stops"],
    summary="[Admin] Activate or deactivate a stop",
)
async def admin_set_stop_status(
    stop_id: uuid.UUID,
    data: StatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> StopResponse:
    try:
        stop = await set_stop_status(stop_id, is_active=data.is_active, db=db)
        return StopResponse.model_validate(stop)
    except StopServiceError as exc:
        _raise(exc)


@router.delete(
    "/admin/stops/{stop_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["Admin — Stops"],
    summary="[Admin] Soft-delete a stop",
)
async def admin_delete_stop(
    stop_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    try:
        await soft_delete_stop(stop_id, db)
    except StopServiceError as exc:
        _raise(exc)
