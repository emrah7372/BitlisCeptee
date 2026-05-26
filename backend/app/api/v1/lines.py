from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, StatusUpdateRequest
from app.schemas.line import (
    LineCreate,
    LineDetailResponse,
    LineResponse,
    LineStopAddRequest,
    LineStopBulkSetRequest,
    LineStopItemResponse,
    LineTypeResponse,
    LineUpdate,
)
from app.services.line_service import (
    LineServiceError,
    add_stop_to_line,
    build_line_detail_response,
    build_stops_list,
    bulk_set_line_stops,
    create_line,
    get_line_by_id,
    get_line_types,
    list_lines,
    remove_stop_from_line,
    set_line_status,
    soft_delete_line,
    update_line,
    get_ordered_stops,
)
from app.services.route_geometry_service import get_line_route_geometry

router = APIRouter()


def _raise(exc: LineServiceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


# ===========================================================================
# Public / Mobile endpoints  (no auth required)
# ===========================================================================


@router.get(
    "/line-types",
    response_model=list[LineTypeResponse],
    tags=["Public — Lines"],
    summary="List available line types",
)
async def public_get_line_types(
    db: AsyncSession = Depends(get_db),
) -> list[LineTypeResponse]:
    types = await get_line_types(db)
    return [LineTypeResponse.model_validate(t) for t in types]


@router.get(
    "/lines",
    response_model=PaginatedResponse[LineResponse],
    tags=["Public — Lines"],
    summary="List active lines (mobile / public)",
)
async def public_list_lines(
    db: AsyncSession = Depends(get_db),
    type: Annotated[str | None, Query(description="Filter by line type: 'city' or 'inter_district'")] = None,
    search: Annotated[str | None, Query(description="Search in code, name, origin, destination")] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PaginatedResponse[LineResponse]:
    """
    Returns only active, non-deleted lines.
    Designed for the Flutter mobile app main screens.
    """
    lines, total = await list_lines(
        db,
        skip=skip,
        limit=limit,
        line_type_code=type,
        is_active=True,  # public always sees only active lines
        search=search,
    )
    return PaginatedResponse(
        items=[LineResponse.model_validate(line) for line in lines],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/lines/{line_id}",
    response_model=LineDetailResponse,
    tags=["Public — Lines"],
    summary="Get line detail with ordered stops (mobile / public)",
)
async def public_get_line_detail(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    direction: Annotated[
        str,
        Query(
            pattern="^(forward|backward)$",
            description="Which leg's ordered stop list to return. Default 'forward'.",
        ),
    ] = "forward",
) -> LineDetailResponse:
    """
    Returns full line detail including ordered stops for the requested leg.
    Returns 404 for inactive or deleted lines.
    This is the primary endpoint for the Flutter route detail screen.
    """
    try:
        line = await get_line_by_id(line_id, db, include_inactive=False, with_stops=True)
        return build_line_detail_response(line, direction=direction)
    except LineServiceError as exc:
        _raise(exc)


@router.get(
    "/lines/{line_id}/route-geometry",
    tags=["Public — Lines"],
    summary="Get real-road route geometry for a line (OSRM, cached)",
)
async def public_get_line_route_geometry(
    line_id: uuid.UUID,
    force_refresh: Annotated[bool, Query(description="Bypass Redis cache")] = False,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Returns the real-road polyline connecting all stops of the line, produced
    by OSRM. Response shape:

    ```
    {
      "line_id":   "<uuid>",
      "source":    "osrm" | "straight" | "empty",
      "distance_m": 12345.6,
      "duration_s": 1789.0,
      "coordinates": [[lat, lng], ...],
      "stop_indices": [0, 42, 87, ...]   // indices into coordinates where stops sit
    }
    ```

    Cached in Redis for 7 days. Use `?force_refresh=true` to bust the cache.
    """
    try:
        # Validate the line exists & is accessible.
        await get_line_by_id(line_id, db, include_inactive=False, with_stops=False)
    except LineServiceError as exc:
        _raise(exc)
    geom = await get_line_route_geometry(line_id, db, force_refresh=force_refresh)
    return geom.to_dict()


# ===========================================================================
# Admin endpoints  (require_admin)
# ===========================================================================


@router.get(
    "/admin/lines",
    response_model=PaginatedResponse[LineResponse],
    tags=["Admin — Lines"],
    summary="[Admin] List all lines including inactive",
)
async def admin_list_lines(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    type: Annotated[str | None, Query()] = None,
    is_active: Annotated[bool | None, Query(description="Filter by active status")] = None,
    search: Annotated[str | None, Query()] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PaginatedResponse[LineResponse]:
    lines, total = await list_lines(
        db,
        skip=skip,
        limit=limit,
        line_type_code=type,
        is_active=is_active,  # None = all, True/False = filtered
        search=search,
    )
    return PaginatedResponse(
        items=[LineResponse.model_validate(line) for line in lines],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/admin/lines",
    response_model=LineResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Lines"],
    summary="[Admin] Create a new line",
)
async def admin_create_line(
    data: LineCreate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> LineResponse:
    try:
        line = await create_line(data, created_by=admin.id, db=db)
        return LineResponse.model_validate(line)
    except LineServiceError as exc:
        _raise(exc)


@router.get(
    "/admin/lines/{line_id}",
    response_model=LineDetailResponse,
    tags=["Admin — Lines"],
    summary="[Admin] Get full line detail including inactive",
)
async def admin_get_line_detail(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> LineDetailResponse:
    try:
        line = await get_line_by_id(line_id, db, include_inactive=True, with_stops=True)
        return build_line_detail_response(line)
    except LineServiceError as exc:
        _raise(exc)


@router.put(
    "/admin/lines/{line_id}",
    response_model=LineResponse,
    tags=["Admin — Lines"],
    summary="[Admin] Update line fields",
)
async def admin_update_line(
    line_id: uuid.UUID,
    data: LineUpdate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> LineResponse:
    try:
        line = await update_line(line_id, data, updated_by=admin.id, db=db)
        return LineResponse.model_validate(line)
    except LineServiceError as exc:
        _raise(exc)


@router.patch(
    "/admin/lines/{line_id}/status",
    response_model=LineResponse,
    tags=["Admin — Lines"],
    summary="[Admin] Activate or deactivate a line",
)
async def admin_set_line_status(
    line_id: uuid.UUID,
    data: StatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> LineResponse:
    try:
        line = await set_line_status(line_id, is_active=data.is_active, db=db)
        return LineResponse.model_validate(line)
    except LineServiceError as exc:
        _raise(exc)


@router.delete(
    "/admin/lines/{line_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["Admin — Lines"],
    summary="[Admin] Soft-delete a line",
)
async def admin_delete_line(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    try:
        await soft_delete_line(line_id, db)
    except LineServiceError as exc:
        _raise(exc)


# ===========================================================================
# Admin — Line-Stop management
# ===========================================================================


@router.get(
    "/admin/lines/{line_id}/stops",
    response_model=list[LineStopItemResponse],
    tags=["Admin — Line Stops"],
    summary="[Admin] Get ordered stops for a line",
)
async def admin_get_line_stops(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    direction: Annotated[
        str,
        Query(
            pattern="^(forward|backward)$",
            description="Route leg: 'forward' (outbound) or 'backward' (return). Default 'forward'.",
        ),
    ] = "forward",
) -> list[LineStopItemResponse]:
    try:
        stops = await get_ordered_stops(line_id, db, direction=direction)
        return build_stops_list(stops)
    except LineServiceError as exc:
        _raise(exc)


@router.post(
    "/admin/lines/{line_id}/stops",
    response_model=list[LineStopItemResponse],
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Line Stops"],
    summary="[Admin] Add a single stop to a line at an explicit position",
)
async def admin_add_stop_to_line(
    line_id: uuid.UUID,
    data: LineStopAddRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[LineStopItemResponse]:
    """
    Inserts the stop at the given sequence_order.
    Returns the full updated ordered stop list.
    Fails if the sequence_order is already taken — use the bulk reorder endpoint to renumber.
    """
    try:
        stops = await add_stop_to_line(line_id, data, db)
        return build_stops_list(stops)
    except LineServiceError as exc:
        _raise(exc)


@router.delete(
    "/admin/lines/{line_id}/stops/{stop_id}",
    response_model=list[LineStopItemResponse],
    tags=["Admin — Line Stops"],
    summary="[Admin] Remove a stop from a line",
)
async def admin_remove_stop_from_line(
    line_id: uuid.UUID,
    stop_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    direction: Annotated[
        str,
        Query(
            pattern="^(forward|backward)$",
            description="Which leg to remove the stop from. Default 'forward'.",
        ),
    ] = "forward",
) -> list[LineStopItemResponse]:
    """
    Removes the stop from the requested leg. Sequence gaps are left intact.
    Use the bulk reorder endpoint to renumber after removal.
    Returns the updated stop list for that leg.
    """
    try:
        stops = await remove_stop_from_line(
            line_id, stop_id, db, direction=direction
        )
        return build_stops_list(stops)
    except LineServiceError as exc:
        _raise(exc)


@router.put(
    "/admin/lines/{line_id}/stops",
    response_model=list[LineStopItemResponse],
    tags=["Admin — Line Stops"],
    summary="[Admin] Bulk replace all stops in a line (reorder)",
)
async def admin_bulk_set_line_stops(
    line_id: uuid.UUID,
    data: LineStopBulkSetRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[LineStopItemResponse]:
    """
    Completely replaces stops on the requested leg with the provided ordered list.
    sequence_order is assigned 1..N based on list position. The opposite
    leg is untouched — editing one direction never wipes the other.
    Send an empty list to clear that leg's stops only.
    This is the primary endpoint for the React admin drag-and-drop route editor.
    """
    try:
        stops = await bulk_set_line_stops(
            line_id, data.stops, db, direction=data.direction
        )
        return build_stops_list(stops)
    except LineServiceError as exc:
        _raise(exc)
