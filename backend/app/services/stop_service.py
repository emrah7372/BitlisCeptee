from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.stop import LineStop, Stop
from app.schemas.stop import StopCreate, StopUpdate


# ---------------------------------------------------------------------------
# Domain errors
# ---------------------------------------------------------------------------


class StopServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class StopNotFoundError(StopServiceError):
    def __init__(self) -> None:
        super().__init__("Stop not found.", status_code=404)


class DuplicateStopCodeError(StopServiceError):
    def __init__(self, code: str) -> None:
        super().__init__(f"A stop with code '{code}' already exists.", status_code=409)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _assert_code_unique(
    code: str,
    db: AsyncSession,
    exclude_id: uuid.UUID | None = None,
) -> None:
    q = select(Stop).where(Stop.code == code, Stop.deleted_at.is_(None))
    if exclude_id:
        q = q.where(Stop.id != exclude_id)
    if (await db.execute(q)).scalar_one_or_none():
        raise DuplicateStopCodeError(code)


# ---------------------------------------------------------------------------
# Stop CRUD
# ---------------------------------------------------------------------------


async def get_stop_by_id(
    stop_id: uuid.UUID,
    db: AsyncSession,
    *,
    include_inactive: bool = True,
) -> Stop:
    """
    Fetch a stop by id. Raises StopNotFoundError if not found or soft-deleted.
    include_inactive=False also filters out is_active=False (public endpoint behavior).
    """
    q = select(Stop).where(Stop.id == stop_id, Stop.deleted_at.is_(None))
    if not include_inactive:
        q = q.where(Stop.is_active.is_(True))

    stop = (await db.execute(q)).scalar_one_or_none()
    if not stop:
        raise StopNotFoundError()
    return stop


async def list_stops(
    db: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 100,
    is_active: bool | None = None,
    is_terminal: bool | None = None,
    scope: str | None = None,
    line_id: uuid.UUID | None = None,
    search: str | None = None,
) -> tuple[list[Stop], int]:
    """
    Paginated stop listing.
    is_active=None returns all (admin). is_active=True is used for public endpoints.
    is_terminal=True filters only terminal/major stops.
    scope filters city / intercity stops; None returns both.
    line_id filters to stops that belong to a specific line's route. When set,
    results are ordered by the line's `sequence_order` instead of alphabetical
    name — so the admin sees the stops in the same order the bus actually
    visits them.
    search matches name and code (case-insensitive).
    """
    q = select(Stop).where(Stop.deleted_at.is_(None))
    ordered_by_sequence = False

    if line_id is not None:
        q = q.join(LineStop, LineStop.stop_id == Stop.id).where(
            LineStop.line_id == line_id
        )
        ordered_by_sequence = True

    if is_active is not None:
        q = q.where(Stop.is_active.is_(is_active))

    if is_terminal is not None:
        q = q.where(Stop.is_terminal.is_(is_terminal))

    if scope is not None:
        q = q.where(Stop.scope == scope)

    if search:
        pattern = f"%{search.strip()}%"
        q = q.where(
            or_(
                Stop.name.ilike(pattern),
                Stop.code.ilike(pattern),
            )
        )

    total: int = (
        await db.execute(select(func.count()).select_from(q.subquery()))
    ).scalar_one()

    if ordered_by_sequence:
        ordered = q.order_by(LineStop.sequence_order.asc())
    else:
        ordered = q.order_by(Stop.name)

    stops = list(
        (await db.execute(ordered.offset(skip).limit(limit))).scalars().all()
    )

    return stops, total


async def create_stop(data: StopCreate, db: AsyncSession) -> Stop:
    if data.code:
        await _assert_code_unique(data.code, db)

    stop = Stop(
        name=data.name.strip(),
        code=data.code.strip().upper() if data.code else None,
        latitude=data.latitude,
        longitude=data.longitude,
        is_terminal=data.is_terminal,
        scope=data.scope.value,
        vehicle_type=data.vehicle_type.value if data.vehicle_type else None,
        is_active=True,
    )
    db.add(stop)
    await db.flush()
    await db.refresh(stop)
    return stop


async def update_stop(
    stop_id: uuid.UUID,
    data: StopUpdate,
    db: AsyncSession,
) -> Stop:
    stop = await get_stop_by_id(stop_id, db)
    update_fields = data.model_dump(exclude_unset=True)

    # Code uniqueness check if code is being changed
    new_code = update_fields.get("code")
    if new_code is not None:
        await _assert_code_unique(new_code, db, exclude_id=stop_id)
        update_fields["code"] = new_code.strip().upper()

    # Enum → string for DB columns
    for enum_field in ("scope", "vehicle_type"):
        if enum_field in update_fields and update_fields[enum_field] is not None:
            val = update_fields[enum_field]
            update_fields[enum_field] = val.value if hasattr(val, "value") else val

    for field, value in update_fields.items():
        setattr(stop, field, value)

    await db.flush()
    await db.refresh(stop)
    return stop


async def set_stop_status(stop_id: uuid.UUID, is_active: bool, db: AsyncSession) -> Stop:
    stop = await get_stop_by_id(stop_id, db)
    stop.is_active = is_active
    await db.flush()
    await db.refresh(stop)
    return stop


async def soft_delete_stop(stop_id: uuid.UUID, db: AsyncSession) -> None:
    stop = await get_stop_by_id(stop_id, db)
    stop.deleted_at = datetime.now(timezone.utc)
    stop.is_active = False
    await db.flush()
