from __future__ import annotations

import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, Field, field_serializer, model_validator

from app.enums import DayType, Direction


# ---------------------------------------------------------------------------
# Schedule Times — requests
# ---------------------------------------------------------------------------


class ScheduleTimeAdd(BaseModel):
    departure_time: time = Field(description="Departure time in HH:MM format, e.g. '07:30'")
    note: str | None = Field(default=None, max_length=100)


class ScheduleTimeUpdate(BaseModel):
    """All fields optional — PATCH semantics."""
    departure_time: time | None = None
    note: str | None = None


class ScheduleTimesBulkReplace(BaseModel):
    """
    Atomic replacement of every departure time for a schedule.

    The admin UI edits a schedule as one block (textarea of "HH:MM" lines
    or a time pill grid), so we take a single list and swap the whole set
    inside one transaction. The previous row-by-row POST/DELETE approach
    could leave a schedule in a partial state on failure.

    Duplicate times in the payload are rejected server-side; callers should
    dedupe in the UI but the DB constraint is the source of truth.
    """

    times: list[time] = Field(
        default_factory=list,
        description="Full set of departure times in HH:MM format",
    )


# ---------------------------------------------------------------------------
# Schedule — requests
# ---------------------------------------------------------------------------


class ScheduleCreate(BaseModel):
    line_id: uuid.UUID
    name: str = Field(min_length=1, max_length=80, description="Display name, e.g. 'Hafta İçi'")
    day_type: DayType
    direction: Direction
    valid_from: date | None = Field(default=None, description="Optional start date for seasonal schedules")
    valid_until: date | None = Field(default=None, description="Optional end date for seasonal schedules")

    @model_validator(mode="after")
    def validate_date_range(self) -> "ScheduleCreate":
        if self.valid_from and self.valid_until and self.valid_from > self.valid_until:
            raise ValueError("valid_from must be before valid_until")
        return self


class ScheduleUpdate(BaseModel):
    """All fields optional — PATCH semantics."""
    name: str | None = Field(default=None, min_length=1, max_length=80)
    day_type: DayType | None = None
    direction: Direction | None = None
    valid_from: date | None = None
    valid_until: date | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> "ScheduleUpdate":
        if self.valid_from and self.valid_until and self.valid_from > self.valid_until:
            raise ValueError("valid_from must be before valid_until")
        return self


# ---------------------------------------------------------------------------
# Schedule Times — responses
# ---------------------------------------------------------------------------


class ScheduleTimeResponse(BaseModel):
    id: uuid.UUID
    schedule_id: uuid.UUID
    departure_time: time
    note: str | None

    model_config = {"from_attributes": True}

    @field_serializer("departure_time")
    def serialize_time(self, v: time) -> str:
        return v.strftime("%H:%M")


# ---------------------------------------------------------------------------
# Schedule — responses
# ---------------------------------------------------------------------------


class ScheduleResponse(BaseModel):
    id: uuid.UUID
    line_id: uuid.UUID
    name: str
    day_type: DayType
    direction: Direction
    valid_from: date | None
    valid_until: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ScheduleWithTimesResponse(ScheduleResponse):
    """Full schedule detail including sorted departure times."""
    times: list[ScheduleTimeResponse] = []


# ---------------------------------------------------------------------------
# Public / Flutter-optimised responses
# ---------------------------------------------------------------------------


class PublicScheduleItem(BaseModel):
    """A single schedule with pre-sorted HH:MM departure strings."""
    id: uuid.UUID
    name: str
    valid_from: date | None
    valid_until: date | None
    times: list[str]  # sorted "HH:MM" strings


class PublicScheduleGroup(BaseModel):
    """All active schedules for a given (day_type, direction) pair."""
    day_type: DayType
    direction: Direction
    schedules: list[PublicScheduleItem]


class PublicLineSchedulesResponse(BaseModel):
    """
    Complete timetable for a line grouped by day_type + direction.
    Optimised for Flutter consumption — no extra processing needed client-side.
    """
    line_id: uuid.UUID
    groups: list[PublicScheduleGroup]


# ---------------------------------------------------------------------------
# Admin grouped view — same shape as the public payload but carries extra
# fields (is_active, times as HH:MM) so the admin can render the "Sefer
# Saatleri" style grid AND flip draft schedules in-place.
# ---------------------------------------------------------------------------


class AdminScheduleItem(BaseModel):
    id: uuid.UUID
    name: str
    valid_from: date | None
    valid_until: date | None
    is_active: bool
    times: list[str]  # sorted "HH:MM" strings


class AdminScheduleGroup(BaseModel):
    day_type: DayType
    direction: Direction
    schedules: list[AdminScheduleItem]


class AdminLineSchedulesResponse(BaseModel):
    """
    Admin-side mirror of PublicLineSchedulesResponse — includes inactive
    schedules and the `is_active` flag per row so the editor can render
    drafts differently.
    """

    line_id: uuid.UUID
    groups: list[AdminScheduleGroup]
