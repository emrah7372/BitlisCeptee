from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.database import get_db
from app.enums import DayType, Direction
from app.models.user import User
from app.schemas.common import StatusUpdateRequest
from app.schemas.schedule import (
    AdminLineSchedulesResponse,
    PublicLineSchedulesResponse,
    ScheduleCreate,
    ScheduleTimeAdd,
    ScheduleTimeResponse,
    ScheduleTimesBulkReplace,
    ScheduleTimeUpdate,
    ScheduleUpdate,
    ScheduleWithTimesResponse,
)
from app.services.schedule_service import (
    ScheduleServiceError,
    add_departure_time,
    create_schedule,
    delete_schedule,
    get_admin_line_schedules,
    get_public_line_schedules,
    get_schedule_by_id,
    list_schedule_times,
    list_schedules,
    remove_departure_time,
    replace_schedule_times,
    set_schedule_status,
    update_departure_time,
    update_schedule,
)

router = APIRouter()


def _raise(exc: ScheduleServiceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


# ===========================================================================
# Public / Mobile endpoints  (no auth required)
# ===========================================================================


@router.get(
    "/lines/{line_id}/schedules",
    response_model=PublicLineSchedulesResponse,
    tags=["Public — Schedules"],
    summary="Get timetable for a line grouped by day type and direction",
)
async def public_get_line_schedules(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> PublicLineSchedulesResponse:
    """
    Returns all **active** schedules for a line, grouped by day_type and
    direction, with departure times pre-sorted as HH:MM strings.

    Optimised for Flutter — no additional processing needed client-side.
    """
    try:
        return await get_public_line_schedules(line_id, db)
    except ScheduleServiceError as exc:
        _raise(exc)


@router.get(
    "/schedules/{schedule_id}",
    response_model=ScheduleWithTimesResponse,
    tags=["Public — Schedules"],
    summary="Get a single active schedule with its departure times",
)
async def public_get_schedule(
    schedule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ScheduleWithTimesResponse:
    """Returns a single active schedule with sorted departure times."""
    try:
        schedule = await get_schedule_by_id(schedule_id, db, include_inactive=False)
        from app.services.schedule_service import _build_with_times
        return _build_with_times(schedule)
    except ScheduleServiceError as exc:
        _raise(exc)


# ===========================================================================
# Admin endpoints  (require_admin)
# ===========================================================================


@router.get(
    "/admin/lines/{line_id}/schedules",
    response_model=AdminLineSchedulesResponse,
    tags=["Admin — Schedules"],
    summary="[Admin] Line timetable grouped for the premium schedule editor",
)
async def admin_get_line_schedules(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminLineSchedulesResponse:
    """
    Mirrors the mobile `/lines/{id}/schedules` payload (day_type × direction
    groups, HH:MM strings) but also includes draft / inactive schedules and
    each row's `is_active` flag. The admin schedule editor renders straight
    off this response without further shaping.
    """
    try:
        return await get_admin_line_schedules(line_id, db)
    except ScheduleServiceError as exc:
        _raise(exc)


@router.get(
    "/admin/schedules",
    response_model=list[ScheduleWithTimesResponse],
    tags=["Admin — Schedules"],
    summary="[Admin] List schedules with optional filters",
)
async def admin_list_schedules(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    line_id: Annotated[uuid.UUID | None, Query(description="Filter by line")] = None,
    day_type: Annotated[DayType | None, Query(description="Filter by day type")] = None,
    direction: Annotated[Direction | None, Query(description="Filter by direction")] = None,
    is_active: Annotated[bool | None, Query(description="Filter by active status")] = None,
) -> list[ScheduleWithTimesResponse]:
    schedules = await list_schedules(
        db,
        line_id=line_id,
        day_type=day_type,
        direction=direction,
        is_active=is_active,
    )
    from app.services.schedule_service import _build_with_times
    return [_build_with_times(s) for s in schedules]


@router.post(
    "/admin/schedules",
    response_model=ScheduleWithTimesResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Schedules"],
    summary="[Admin] Create a new schedule for a line",
)
async def admin_create_schedule(
    data: ScheduleCreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ScheduleWithTimesResponse:
    """
    Creates a schedule. The combination of `(line_id, name, day_type, direction)`
    must be unique.
    """
    try:
        schedule = await create_schedule(data, db)
        from app.services.schedule_service import _build_with_times
        return _build_with_times(schedule)
    except ScheduleServiceError as exc:
        _raise(exc)


@router.get(
    "/admin/schedules/{schedule_id}",
    response_model=ScheduleWithTimesResponse,
    tags=["Admin — Schedules"],
    summary="[Admin] Get schedule detail with departure times",
)
async def admin_get_schedule(
    schedule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ScheduleWithTimesResponse:
    try:
        schedule = await get_schedule_by_id(schedule_id, db, include_inactive=True)
        from app.services.schedule_service import _build_with_times
        return _build_with_times(schedule)
    except ScheduleServiceError as exc:
        _raise(exc)


@router.put(
    "/admin/schedules/{schedule_id}",
    response_model=ScheduleWithTimesResponse,
    tags=["Admin — Schedules"],
    summary="[Admin] Update schedule fields",
)
async def admin_update_schedule(
    schedule_id: uuid.UUID,
    data: ScheduleUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ScheduleWithTimesResponse:
    """PATCH semantics — only provided fields are updated."""
    try:
        schedule = await update_schedule(schedule_id, data, db)
        from app.services.schedule_service import _build_with_times
        return _build_with_times(schedule)
    except ScheduleServiceError as exc:
        _raise(exc)


@router.patch(
    "/admin/schedules/{schedule_id}/status",
    response_model=ScheduleWithTimesResponse,
    tags=["Admin — Schedules"],
    summary="[Admin] Activate or deactivate a schedule",
)
async def admin_set_schedule_status(
    schedule_id: uuid.UUID,
    data: StatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ScheduleWithTimesResponse:
    try:
        schedule = await set_schedule_status(schedule_id, is_active=data.is_active, db=db)
        from app.services.schedule_service import _build_with_times
        return _build_with_times(schedule)
    except ScheduleServiceError as exc:
        _raise(exc)


@router.delete(
    "/admin/schedules/{schedule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["Admin — Schedules"],
    summary="[Admin] Delete a schedule and all its departure times",
)
async def admin_delete_schedule(
    schedule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    """Hard delete — all associated departure times are removed via cascade."""
    try:
        await delete_schedule(schedule_id, db)
    except ScheduleServiceError as exc:
        _raise(exc)


# ===========================================================================
# Admin — Departure time management
# ===========================================================================


@router.get(
    "/admin/schedules/{schedule_id}/times",
    response_model=list[ScheduleTimeResponse],
    tags=["Admin — Schedule Times"],
    summary="[Admin] List departure times for a schedule",
)
async def admin_list_times(
    schedule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[ScheduleTimeResponse]:
    try:
        times = await list_schedule_times(schedule_id, db)
        return [ScheduleTimeResponse.model_validate(st) for st in times]
    except ScheduleServiceError as exc:
        _raise(exc)


@router.post(
    "/admin/schedules/{schedule_id}/times",
    response_model=ScheduleTimeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Schedule Times"],
    summary="[Admin] Add a departure time to a schedule",
)
async def admin_add_time(
    schedule_id: uuid.UUID,
    data: ScheduleTimeAdd,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ScheduleTimeResponse:
    """Departure times must be unique within a schedule."""
    try:
        st = await add_departure_time(schedule_id, data, db)
        return ScheduleTimeResponse.model_validate(st)
    except ScheduleServiceError as exc:
        _raise(exc)


@router.put(
    "/admin/schedules/{schedule_id}/times",
    response_model=list[ScheduleTimeResponse],
    tags=["Admin — Schedule Times"],
    summary="[Admin] Replace all departure times (atomic)",
)
async def admin_replace_times(
    schedule_id: uuid.UUID,
    data: ScheduleTimesBulkReplace,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[ScheduleTimeResponse]:
    """
    Atomically replace every departure time for a schedule with the given
    list. Useful for the admin "edit all times at once" flow — the old
    row-by-row POST/DELETE approach could leave the schedule in a partial
    state if one call failed.
    """
    try:
        rows = await replace_schedule_times(schedule_id, data.times, db)
        return [ScheduleTimeResponse.model_validate(r) for r in rows]
    except ScheduleServiceError as exc:
        _raise(exc)


@router.put(
    "/admin/schedules/{schedule_id}/times/{time_id}",
    response_model=ScheduleTimeResponse,
    tags=["Admin — Schedule Times"],
    summary="[Admin] Update a departure time",
)
async def admin_update_time(
    schedule_id: uuid.UUID,
    time_id: uuid.UUID,
    data: ScheduleTimeUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ScheduleTimeResponse:
    """
    `schedule_id` in the path is used for context/documentation.
    The actual lookup is by `time_id`.
    """
    try:
        st = await update_departure_time(time_id, data, db)
        return ScheduleTimeResponse.model_validate(st)
    except ScheduleServiceError as exc:
        _raise(exc)


@router.delete(
    "/admin/schedules/{schedule_id}/times/{time_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["Admin — Schedule Times"],
    summary="[Admin] Remove a departure time from a schedule",
)
async def admin_remove_time(
    schedule_id: uuid.UUID,
    time_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    try:
        await remove_departure_time(time_id, db)
    except ScheduleServiceError as exc:
        _raise(exc)
