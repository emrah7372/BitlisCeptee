from __future__ import annotations

import uuid
from datetime import datetime, time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.enums import DayType, Direction
from app.models.line import Line
from app.models.schedule import Schedule, ScheduleTime
from app.schemas.schedule import (
    AdminLineSchedulesResponse,
    AdminScheduleGroup,
    AdminScheduleItem,
    PublicLineSchedulesResponse,
    PublicScheduleGroup,
    PublicScheduleItem,
    ScheduleCreate,
    ScheduleTimeAdd,
    ScheduleTimeUpdate,
    ScheduleUpdate,
    ScheduleWithTimesResponse,
)

# ---------------------------------------------------------------------------
# Domain errors
# ---------------------------------------------------------------------------


class ScheduleServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class ScheduleNotFoundError(ScheduleServiceError):
    def __init__(self) -> None:
        super().__init__("Schedule not found.", status_code=404)


class ScheduleTimeNotFoundError(ScheduleServiceError):
    def __init__(self) -> None:
        super().__init__("Departure time not found.", status_code=404)


class ScheduleLineNotFoundError(ScheduleServiceError):
    def __init__(self) -> None:
        super().__init__("Line not found.", status_code=404)


class DuplicateScheduleError(ScheduleServiceError):
    def __init__(self) -> None:
        super().__init__(
            "A schedule with the same name, direction and day_type already exists for this line.",
            status_code=409,
        )


class DuplicateDepartureTimeError(ScheduleServiceError):
    def __init__(self, t: str) -> None:
        super().__init__(
            f"Departure time '{t}' already exists in this schedule.",
            status_code=409,
        )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_DAY_TYPE_ORDER = {
    DayType.weekday: 0,
    DayType.saturday: 1,
    DayType.sunday: 2,
    DayType.all: 3,
}

_DIRECTION_ORDER = {
    Direction.forward: 0,
    Direction.backward: 1,
}


def _time_to_str(t: time) -> str:
    return t.strftime("%H:%M")


async def _assert_line_exists(line_id: uuid.UUID, db: AsyncSession) -> None:
    result = await db.execute(
        select(Line).where(Line.id == line_id, Line.deleted_at.is_(None))
    )
    if not result.scalar_one_or_none():
        raise ScheduleLineNotFoundError()


async def _assert_schedule_unique(
    line_id: uuid.UUID,
    name: str,
    day_type: DayType,
    direction: Direction,
    db: AsyncSession,
    exclude_id: uuid.UUID | None = None,
) -> None:
    q = select(Schedule).where(
        Schedule.line_id == line_id,
        Schedule.name == name,
        Schedule.day_type == day_type.value,
        Schedule.direction == direction.value,
    )
    if exclude_id:
        q = q.where(Schedule.id != exclude_id)
    if (await db.execute(q)).scalar_one_or_none():
        raise DuplicateScheduleError()


async def _assert_departure_time_unique(
    schedule_id: uuid.UUID,
    departure_time: time,
    db: AsyncSession,
    exclude_id: uuid.UUID | None = None,
) -> None:
    q = select(ScheduleTime).where(
        ScheduleTime.schedule_id == schedule_id,
        ScheduleTime.departure_time == departure_time,
    )
    if exclude_id:
        q = q.where(ScheduleTime.id != exclude_id)
    if (await db.execute(q)).scalar_one_or_none():
        raise DuplicateDepartureTimeError(_time_to_str(departure_time))


async def _load_schedule(schedule_id: uuid.UUID, db: AsyncSession) -> Schedule:
    """Load a schedule with its times eagerly. Raises ScheduleNotFoundError if missing."""
    result = await db.execute(
        select(Schedule)
        .where(Schedule.id == schedule_id)
        .options(selectinload(Schedule.schedule_times))
    )
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise ScheduleNotFoundError()
    return schedule


def _build_with_times(schedule: Schedule) -> ScheduleWithTimesResponse:
    from app.schemas.schedule import ScheduleTimeResponse

    sorted_times = sorted(schedule.schedule_times, key=lambda st: st.departure_time)
    return ScheduleWithTimesResponse(
        id=schedule.id,
        line_id=schedule.line_id,
        name=schedule.name,
        day_type=DayType(schedule.day_type),
        direction=Direction(schedule.direction),
        valid_from=schedule.valid_from,
        valid_until=schedule.valid_until,
        is_active=schedule.is_active,
        created_at=schedule.created_at,
        updated_at=schedule.updated_at,
        times=[ScheduleTimeResponse.model_validate(st) for st in sorted_times],
    )


# ---------------------------------------------------------------------------
# Schedule CRUD
# ---------------------------------------------------------------------------


async def get_schedule_by_id(
    schedule_id: uuid.UUID,
    db: AsyncSession,
    *,
    include_inactive: bool = True,
) -> Schedule:
    q = (
        select(Schedule)
        .where(Schedule.id == schedule_id)
        .options(selectinload(Schedule.schedule_times))
    )
    if not include_inactive:
        q = q.where(Schedule.is_active.is_(True))

    schedule = (await db.execute(q)).scalar_one_or_none()
    if not schedule:
        raise ScheduleNotFoundError()
    return schedule


async def list_schedules(
    db: AsyncSession,
    *,
    line_id: uuid.UUID | None = None,
    day_type: DayType | None = None,
    direction: Direction | None = None,
    is_active: bool | None = None,
) -> list[Schedule]:
    """Return schedules with their times loaded. All filters are optional."""
    q = select(Schedule).options(selectinload(Schedule.schedule_times))

    if line_id is not None:
        q = q.where(Schedule.line_id == line_id)
    if day_type is not None:
        q = q.where(Schedule.day_type == day_type.value)
    if direction is not None:
        q = q.where(Schedule.direction == direction.value)
    if is_active is not None:
        q = q.where(Schedule.is_active.is_(is_active))

    q = q.order_by(Schedule.line_id, Schedule.day_type, Schedule.direction, Schedule.name)
    result = await db.execute(q)
    return list(result.scalars().all())


async def create_schedule(data: ScheduleCreate, db: AsyncSession) -> Schedule:
    await _assert_line_exists(data.line_id, db)
    await _assert_schedule_unique(data.line_id, data.name, data.day_type, data.direction, db)

    schedule = Schedule(
        line_id=data.line_id,
        name=data.name.strip(),
        day_type=data.day_type.value,
        direction=data.direction.value,
        valid_from=data.valid_from,
        valid_until=data.valid_until,
        is_active=True,
    )
    db.add(schedule)
    await db.flush()

    return await _load_schedule(schedule.id, db)


async def update_schedule(
    schedule_id: uuid.UUID,
    data: ScheduleUpdate,
    db: AsyncSession,
) -> Schedule:
    schedule = await _load_schedule(schedule_id, db)
    updates = data.model_dump(exclude_unset=True)

    # Resolve new uniqueness constraint values (use current values as fallback)
    new_name = updates.get("name", schedule.name)
    new_day_type = DayType(updates["day_type"]) if "day_type" in updates else DayType(schedule.day_type)
    new_direction = Direction(updates["direction"]) if "direction" in updates else Direction(schedule.direction)

    needs_unique_check = any(k in updates for k in ("name", "day_type", "direction"))
    if needs_unique_check:
        await _assert_schedule_unique(
            schedule.line_id,
            new_name,
            new_day_type,
            new_direction,
            db,
            exclude_id=schedule_id,
        )

    # Apply updates
    if "name" in updates:
        schedule.name = updates["name"].strip()
    if "day_type" in updates:
        schedule.day_type = new_day_type.value
    if "direction" in updates:
        schedule.direction = new_direction.value
    if "valid_from" in updates:
        schedule.valid_from = updates["valid_from"]
    if "valid_until" in updates:
        schedule.valid_until = updates["valid_until"]

    await db.flush()
    return await _load_schedule(schedule_id, db)


async def set_schedule_status(
    schedule_id: uuid.UUID,
    is_active: bool,
    db: AsyncSession,
) -> Schedule:
    schedule = await _load_schedule(schedule_id, db)
    schedule.is_active = is_active
    await db.flush()
    return await _load_schedule(schedule_id, db)


async def delete_schedule(schedule_id: uuid.UUID, db: AsyncSession) -> None:
    """Hard delete — cascade removes all associated schedule_times."""
    schedule = await _load_schedule(schedule_id, db)
    await db.delete(schedule)
    await db.flush()


# ---------------------------------------------------------------------------
# Departure time management
# ---------------------------------------------------------------------------


async def list_schedule_times(schedule_id: uuid.UUID, db: AsyncSession) -> list[ScheduleTime]:
    """Return sorted departure times for a schedule. Validates schedule exists."""
    await _load_schedule(schedule_id, db)

    result = await db.execute(
        select(ScheduleTime)
        .where(ScheduleTime.schedule_id == schedule_id)
        .order_by(ScheduleTime.departure_time)
    )
    return list(result.scalars().all())


async def add_departure_time(
    schedule_id: uuid.UUID,
    data: ScheduleTimeAdd,
    db: AsyncSession,
) -> ScheduleTime:
    await _load_schedule(schedule_id, db)
    await _assert_departure_time_unique(schedule_id, data.departure_time, db)

    st = ScheduleTime(
        schedule_id=schedule_id,
        departure_time=data.departure_time,
        note=data.note,
    )
    db.add(st)
    await db.flush()
    await db.refresh(st)
    return st


async def update_departure_time(
    time_id: uuid.UUID,
    data: ScheduleTimeUpdate,
    db: AsyncSession,
) -> ScheduleTime:
    result = await db.execute(
        select(ScheduleTime).where(ScheduleTime.id == time_id)
    )
    st = result.scalar_one_or_none()
    if not st:
        raise ScheduleTimeNotFoundError()

    updates = data.model_dump(exclude_unset=True)

    if "departure_time" in updates and updates["departure_time"] != st.departure_time:
        await _assert_departure_time_unique(
            st.schedule_id,
            updates["departure_time"],
            db,
            exclude_id=time_id,
        )
        st.departure_time = updates["departure_time"]

    if "note" in updates:
        st.note = updates["note"]

    await db.flush()
    await db.refresh(st)
    return st


async def remove_departure_time(time_id: uuid.UUID, db: AsyncSession) -> None:
    result = await db.execute(
        select(ScheduleTime).where(ScheduleTime.id == time_id)
    )
    st = result.scalar_one_or_none()
    if not st:
        raise ScheduleTimeNotFoundError()
    await db.delete(st)
    await db.flush()


async def replace_schedule_times(
    schedule_id: uuid.UUID,
    times: list[time],
    db: AsyncSession,
) -> list[ScheduleTime]:
    """
    Atomically swap every departure time for a schedule.

    Wraps delete-all + insert-all in a single transaction so a failure
    mid-way cannot leave a schedule with a partial set of times. Duplicate
    entries in the input list are collapsed (silently — the UI shouldn't
    send dupes but we don't want to punish the user if they do).

    Returns the freshly persisted times, sorted ascending.
    """
    schedule = await _load_schedule(schedule_id, db)

    # Collapse duplicates while preserving order — dict-from-iter trick.
    dedup_times: list[time] = list(dict.fromkeys(times))

    # Wipe existing rows in one statement
    existing = (
        await db.execute(
            select(ScheduleTime).where(ScheduleTime.schedule_id == schedule.id)
        )
    ).scalars().all()
    for row in existing:
        await db.delete(row)

    # Flush the deletes before inserting so the unique constraint
    # (schedule_id, departure_time) doesn't trip on a replaced-but-still-
    # pending row from the DB's perspective.
    await db.flush()

    new_rows: list[ScheduleTime] = []
    for t in dedup_times:
        row = ScheduleTime(schedule_id=schedule.id, departure_time=t)
        db.add(row)
        new_rows.append(row)

    await db.flush()
    new_rows.sort(key=lambda r: r.departure_time)
    return new_rows


# ---------------------------------------------------------------------------
# Public / Flutter grouped response
# ---------------------------------------------------------------------------


async def get_public_line_schedules(
    line_id: uuid.UUID,
    db: AsyncSession,
    *,
    include_inactive: bool = False,
) -> PublicLineSchedulesResponse:
    """
    Returns all active schedules for a line, grouped by (day_type, direction)
    with sorted departure time strings. Designed for Flutter.

    When `include_inactive=True` (admin use only) inactive/draft schedules
    are included too, so the admin can edit them from the same grouped view
    the mobile app uses.
    """
    await _assert_line_exists(line_id, db)

    schedules = await list_schedules(
        db,
        line_id=line_id,
        is_active=None if include_inactive else True,
    )

    # Build group map: (day_type, direction) -> list[PublicScheduleItem]
    group_map: dict[tuple[str, str], list[PublicScheduleItem]] = {}

    for schedule in schedules:
        key = (schedule.day_type, schedule.direction)
        sorted_times = sorted(schedule.schedule_times, key=lambda st: st.departure_time)

        item = PublicScheduleItem(
            id=schedule.id,
            name=schedule.name,
            valid_from=schedule.valid_from,
            valid_until=schedule.valid_until,
            times=[_time_to_str(st.departure_time) for st in sorted_times],
        )

        if key not in group_map:
            group_map[key] = []
        group_map[key].append(item)

    # Sort groups: weekday → saturday → sunday → all, then forward → backward
    sorted_keys = sorted(
        group_map.keys(),
        key=lambda k: (
            _DAY_TYPE_ORDER.get(DayType(k[0]), 99),
            _DIRECTION_ORDER.get(Direction(k[1]), 99),
        ),
    )

    groups = [
        PublicScheduleGroup(
            day_type=DayType(dt),
            direction=Direction(d),
            schedules=group_map[(dt, d)],
        )
        for dt, d in sorted_keys
    ]

    return PublicLineSchedulesResponse(line_id=line_id, groups=groups)


async def get_admin_line_schedules(
    line_id: uuid.UUID,
    db: AsyncSession,
) -> AdminLineSchedulesResponse:
    """
    Admin view of the line timetable. Same shape as the public grouped
    response but includes `is_active` so drafts can be rendered with a
    distinct style in the editor.
    """
    await _assert_line_exists(line_id, db)

    schedules = await list_schedules(db, line_id=line_id, is_active=None)

    group_map: dict[tuple[str, str], list[AdminScheduleItem]] = {}
    for schedule in schedules:
        key = (schedule.day_type, schedule.direction)
        sorted_times = sorted(
            schedule.schedule_times, key=lambda st: st.departure_time
        )
        item = AdminScheduleItem(
            id=schedule.id,
            name=schedule.name,
            valid_from=schedule.valid_from,
            valid_until=schedule.valid_until,
            is_active=schedule.is_active,
            times=[_time_to_str(st.departure_time) for st in sorted_times],
        )
        group_map.setdefault(key, []).append(item)

    sorted_keys = sorted(
        group_map.keys(),
        key=lambda k: (
            _DAY_TYPE_ORDER.get(DayType(k[0]), 99),
            _DIRECTION_ORDER.get(Direction(k[1]), 99),
        ),
    )

    groups = [
        AdminScheduleGroup(
            day_type=DayType(dt),
            direction=Direction(d),
            schedules=group_map[(dt, d)],
        )
        for dt, d in sorted_keys
    ]
    return AdminLineSchedulesResponse(line_id=line_id, groups=groups)
