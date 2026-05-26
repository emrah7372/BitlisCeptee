from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import and_, delete, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.line import Line, LineType
from app.models.stop import LineStop, Stop
from app.schemas.line import (
    LineCreate,
    LineDetailResponse,
    LineStopAddRequest,
    LineStopBulkItem,
    LineStopItemResponse,
    LineTypeResponse,
    LineUpdate,
)

# ---------------------------------------------------------------------------
# Domain errors
# ---------------------------------------------------------------------------


class LineServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class LineNotFoundError(LineServiceError):
    def __init__(self) -> None:
        super().__init__("Line not found.", status_code=404)


class DuplicateLineCodeError(LineServiceError):
    def __init__(self, code: str) -> None:
        super().__init__(f"A line with code '{code}' already exists.", status_code=409)


class LineTypeNotFoundError(LineServiceError):
    def __init__(self, code: str) -> None:
        super().__init__(
            f"Line type '{code}' is not valid. Use 'city' or 'inter_district'.",
            status_code=422,
        )


class StopNotFoundError(LineServiceError):
    def __init__(self, stop_id: uuid.UUID | None = None) -> None:
        msg = f"Stop '{stop_id}' not found." if stop_id else "One or more stops were not found."
        super().__init__(msg, status_code=422)


class StopAlreadyInLineError(LineServiceError):
    def __init__(self) -> None:
        super().__init__("This stop is already assigned to the line.", status_code=409)


class SequenceOrderConflictError(LineServiceError):
    def __init__(self, order: int) -> None:
        super().__init__(
            f"Sequence order {order} is already used in this line.",
            status_code=409,
        )


class StopNotInLineError(LineServiceError):
    def __init__(self) -> None:
        super().__init__("Stop is not assigned to this line.", status_code=404)


# ---------------------------------------------------------------------------
# Seed — idempotently insert required lookup data
# ---------------------------------------------------------------------------

_LINE_TYPES_SEED = [
    {"id": 1, "code": "city", "label": "Şehir İçi"},
    {"id": 2, "code": "inter_district", "label": "İlçeler Arası"},
]


async def ensure_line_types_seeded(db: AsyncSession) -> None:
    """
    Idempotently insert the two line types on startup.
    Safe to call multiple times — skips existing records.
    """
    for lt in _LINE_TYPES_SEED:
        result = await db.execute(select(LineType).where(LineType.id == lt["id"]))
        if not result.scalar_one_or_none():
            db.add(LineType(id=lt["id"], code=lt["code"], label=lt["label"]))
    await db.commit()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _resolve_line_type(code: str, db: AsyncSession) -> LineType:
    result = await db.execute(select(LineType).where(LineType.code == code))
    lt = result.scalar_one_or_none()
    if not lt:
        raise LineTypeNotFoundError(code)
    return lt


async def _assert_code_unique(
    code: str,
    db: AsyncSession,
    exclude_id: uuid.UUID | None = None,
) -> None:
    q = select(Line).where(Line.code == code, Line.deleted_at.is_(None))
    if exclude_id:
        q = q.where(Line.id != exclude_id)
    if (await db.execute(q)).scalar_one_or_none():
        raise DuplicateLineCodeError(code)


def _build_stop_item(ls: LineStop) -> LineStopItemResponse:
    return LineStopItemResponse(
        line_stop_id=ls.id,
        sequence_order=ls.sequence_order,
        direction=ls.direction,
        stop_id=ls.stop_id,
        name=ls.stop.name,
        code=ls.stop.code,
        latitude=float(ls.stop.latitude),
        longitude=float(ls.stop.longitude),
        is_terminal=ls.stop.is_terminal,
        distance_from_origin_m=ls.distance_from_origin_m,
        estimated_duration_sec=ls.estimated_duration_sec,
    )


def build_line_detail_response(
    line: Line,
    direction: str = "forward",
) -> LineDetailResponse:
    """Convert a Line ORM object (with loaded line_stops + stops) to LineDetailResponse.

    Filters line_stops to the requested leg (default 'forward') so the
    payload stays a single-direction ordered list — matches what the
    mobile detail screen expects.
    """
    sorted_stops = sorted(
        (ls for ls in line.line_stops if ls.direction == direction),
        key=lambda ls: ls.sequence_order,
    )
    return LineDetailResponse(
        id=line.id,
        code=line.code,
        name=line.name,
        line_type=LineTypeResponse.model_validate(line.line_type) if line.line_type else None,
        origin_label=line.origin_label,
        destination_label=line.destination_label,
        color_hex=line.color_hex,
        is_active=line.is_active,
        created_at=line.created_at,
        updated_at=line.updated_at,
        route_geojson=line.route_geojson,
        operator_notes=line.operator_notes,
        stops=[_build_stop_item(ls) for ls in sorted_stops],
    )


def build_stops_list(line_stops: list[LineStop]) -> list[LineStopItemResponse]:
    return [_build_stop_item(ls) for ls in sorted(line_stops, key=lambda ls: ls.sequence_order)]


# ---------------------------------------------------------------------------
# Line type queries
# ---------------------------------------------------------------------------


async def get_line_types(db: AsyncSession) -> list[LineType]:
    result = await db.execute(select(LineType).order_by(LineType.id))
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Line CRUD
# ---------------------------------------------------------------------------


async def get_line_by_id(
    line_id: uuid.UUID,
    db: AsyncSession,
    *,
    include_inactive: bool = True,
    with_stops: bool = False,
) -> Line:
    """
    Fetch a line by id. Raises LineNotFoundError if not found or soft-deleted.
    include_inactive=False also filters out is_active=False lines (used for public endpoints).
    with_stops=True eagerly loads line_type + line_stops + stops.
    """
    q = select(Line).where(Line.id == line_id, Line.deleted_at.is_(None))

    if not include_inactive:
        q = q.where(Line.is_active.is_(True))

    if with_stops:
        q = q.options(
            selectinload(Line.line_type),
            selectinload(Line.line_stops).selectinload(LineStop.stop),
        )
    else:
        q = q.options(selectinload(Line.line_type))

    line = (await db.execute(q)).scalar_one_or_none()
    if not line:
        raise LineNotFoundError()
    return line


async def list_lines(
    db: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 50,
    line_type_code: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> tuple[list[Line], int]:
    """
    Paginated line listing with optional filters.
    is_active=None returns all lines (admin view).
    is_active=True returns only active lines (public view).
    """
    q = (
        select(Line)
        .where(Line.deleted_at.is_(None))
        .options(selectinload(Line.line_type))
    )

    if is_active is not None:
        q = q.where(Line.is_active.is_(is_active))

    if line_type_code:
        q = q.join(LineType, Line.line_type_id == LineType.id).where(
            LineType.code == line_type_code
        )

    if search:
        pattern = f"%{search.strip()}%"
        # Match a line if any stop on its route also matches the pattern.
        # Lets the mobile search box turn "Tatvan Otogarı" into the lines
        # passing through that stop, not just lines that mention "Tatvan"
        # in their code/name/endpoints.
        stop_match = exists().where(
            and_(
                LineStop.line_id == Line.id,
                LineStop.stop_id == Stop.id,
                Stop.deleted_at.is_(None),
                Stop.is_active.is_(True),
                or_(
                    Stop.name.ilike(pattern),
                    Stop.code.ilike(pattern),
                ),
            )
        )
        q = q.where(
            or_(
                Line.code.ilike(pattern),
                Line.name.ilike(pattern),
                Line.origin_label.ilike(pattern),
                Line.destination_label.ilike(pattern),
                stop_match,
            )
        )

    total: int = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    lines = list((await db.execute(q.order_by(Line.code).offset(skip).limit(limit))).scalars().all())

    return lines, total


async def create_line(
    data: LineCreate,
    created_by: uuid.UUID,
    db: AsyncSession,
) -> Line:
    await _assert_code_unique(data.code, db)
    line_type = await _resolve_line_type(data.line_type_code, db)

    line = Line(
        code=data.code.strip().upper(),
        name=data.name.strip(),
        line_type_id=line_type.id,
        origin_label=data.origin_label.strip(),
        destination_label=data.destination_label.strip(),
        color_hex=data.color_hex,
        route_geojson=data.route_geojson,
        operator_notes=data.operator_notes,
        is_active=True,
        created_by=created_by,
        updated_by=created_by,
    )
    db.add(line)
    await db.flush()

    # Return with relationships loaded
    return await get_line_by_id(line.id, db)


async def update_line(
    line_id: uuid.UUID,
    data: LineUpdate,
    updated_by: uuid.UUID,
    db: AsyncSession,
) -> Line:
    line = await get_line_by_id(line_id, db)
    update_fields = data.model_dump(exclude_unset=True)

    # Handle code uniqueness check separately
    if "code" in update_fields:
        new_code: str = update_fields.pop("code")
        await _assert_code_unique(new_code, db, exclude_id=line_id)
        line.code = new_code.strip().upper()

    # Handle line_type_code resolution
    if "line_type_code" in update_fields:
        lt = await _resolve_line_type(update_fields.pop("line_type_code"), db)
        line.line_type_id = lt.id

    # Apply remaining fields directly
    for field, value in update_fields.items():
        setattr(line, field, value)

    line.updated_by = updated_by
    await db.flush()

    return await get_line_by_id(line_id, db)


async def set_line_status(line_id: uuid.UUID, is_active: bool, db: AsyncSession) -> Line:
    line = await get_line_by_id(line_id, db)
    line.is_active = is_active
    await db.flush()
    return await get_line_by_id(line_id, db)


async def soft_delete_line(line_id: uuid.UUID, db: AsyncSession) -> None:
    line = await get_line_by_id(line_id, db)
    line.deleted_at = datetime.now(timezone.utc)
    line.is_active = False
    await db.flush()


# ---------------------------------------------------------------------------
# Line-Stop management
# ---------------------------------------------------------------------------


async def get_ordered_stops(
    line_id: uuid.UUID,
    db: AsyncSession,
    direction: str = "forward",
) -> list[LineStop]:
    """Return line_stops for the given leg, in sequence_order, with stop eagerly loaded."""
    # Ensure line exists
    await get_line_by_id(line_id, db)

    result = await db.execute(
        select(LineStop)
        .where(
            LineStop.line_id == line_id,
            LineStop.direction == direction,
        )
        .order_by(LineStop.sequence_order)
        .options(selectinload(LineStop.stop))
    )
    return list(result.scalars().all())


async def add_stop_to_line(
    line_id: uuid.UUID,
    data: LineStopAddRequest,
    db: AsyncSession,
) -> list[LineStop]:
    """
    Add a single stop at the given sequence position on the requested leg.
    Returns the full updated ordered stop list for that leg.
    """
    # Ensure line exists
    await get_line_by_id(line_id, db)

    # Ensure stop exists
    stop = (
        await db.execute(
            select(Stop).where(Stop.id == data.stop_id, Stop.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if not stop:
        raise StopNotFoundError(data.stop_id)

    # Prevent duplicate stop on the same leg of the same line.
    # The same stop can legitimately appear on both legs (e.g. a turnaround
    # that uses a stop on both directions), so the uniqueness check is
    # scoped to (line_id, direction, stop_id).
    existing = (
        await db.execute(
            select(LineStop).where(
                LineStop.line_id == line_id,
                LineStop.direction == data.direction,
                LineStop.stop_id == data.stop_id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise StopAlreadyInLineError()

    # Prevent duplicate sequence_order on the same leg.
    order_taken = (
        await db.execute(
            select(LineStop).where(
                LineStop.line_id == line_id,
                LineStop.direction == data.direction,
                LineStop.sequence_order == data.sequence_order,
            )
        )
    ).scalar_one_or_none()
    if order_taken:
        raise SequenceOrderConflictError(data.sequence_order)

    ls = LineStop(
        line_id=line_id,
        stop_id=data.stop_id,
        direction=data.direction,
        sequence_order=data.sequence_order,
        distance_from_origin_m=data.distance_from_origin_m,
        estimated_duration_sec=data.estimated_duration_sec,
    )
    db.add(ls)
    await db.flush()

    return await get_ordered_stops(line_id, db, direction=data.direction)


async def remove_stop_from_line(
    line_id: uuid.UUID,
    stop_id: uuid.UUID,
    db: AsyncSession,
    direction: str = "forward",
) -> list[LineStop]:
    """
    Remove a stop from a line by stop_id on the given leg.
    Sequence gaps are left intact — use bulk_set_line_stops to renumber.
    Returns the updated ordered stop list for that leg.
    """
    await get_line_by_id(line_id, db)

    ls = (
        await db.execute(
            select(LineStop).where(
                LineStop.line_id == line_id,
                LineStop.direction == direction,
                LineStop.stop_id == stop_id,
            )
        )
    ).scalar_one_or_none()

    if not ls:
        raise StopNotInLineError()

    await db.delete(ls)
    await db.flush()

    return await get_ordered_stops(line_id, db, direction=direction)


async def bulk_set_line_stops(
    line_id: uuid.UUID,
    stops: list[LineStopBulkItem],
    db: AsyncSession,
    direction: str = "forward",
) -> list[LineStop]:
    """
    Atomically replace all stops on the given leg with the provided ordered list.
    sequence_order is assigned 1..N based on list position.
    Sending an empty list clears the leg's stops only — the other leg is
    untouched.

    Validates all stop_ids exist before any deletion.
    """
    await get_line_by_id(line_id, db)

    # Validate all stops exist (before any mutation)
    if stops:
        stop_ids = [item.stop_id for item in stops]
        found_ids = {
            s.id
            for s in (
                await db.execute(
                    select(Stop.id).where(
                        Stop.id.in_(stop_ids), Stop.deleted_at.is_(None)
                    )
                )
            ).scalars()
        }
        for item in stops:
            if item.stop_id not in found_ids:
                raise StopNotFoundError(item.stop_id)

    # Atomic replace within the chosen leg only — the opposite leg's
    # sequence stays intact, so editing one direction never blows away
    # the other.
    await db.execute(
        delete(LineStop).where(
            LineStop.line_id == line_id,
            LineStop.direction == direction,
        )
    )

    new_records: list[LineStop] = []
    for i, item in enumerate(stops, start=1):
        ls = LineStop(
            line_id=line_id,
            stop_id=item.stop_id,
            direction=direction,
            sequence_order=i,
            distance_from_origin_m=item.distance_from_origin_m,
            estimated_duration_sec=item.estimated_duration_sec,
        )
        db.add(ls)
        new_records.append(ls)

    await db.flush()

    # Reload with stop relationships for response building
    return await get_ordered_stops(line_id, db, direction=direction)
