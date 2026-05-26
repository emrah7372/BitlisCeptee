from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Summary cards  (top-level KPI strip in React admin)
# ---------------------------------------------------------------------------


class DashboardSummary(BaseModel):
    # Users
    total_users: int
    active_users: int
    # Lines & stops
    total_lines: int
    active_lines: int
    total_stops: int
    active_stops: int
    # Schedules
    total_schedules: int
    active_schedules: int
    # Vehicles & trips
    total_vehicles: int
    active_vehicles: int
    active_trips: int
    # Announcements
    published_announcements: int
    active_announcements: int       # published + not expired
    # Push
    total_push_tokens: int


# ---------------------------------------------------------------------------
# Breakdown analytics  (charts / grouped counts)
# ---------------------------------------------------------------------------


class LineTypeCount(BaseModel):
    code: str
    label: str
    total: int
    active: int


class DayTypeCount(BaseModel):
    day_type: str
    total: int
    active: int


class CountByLabel(BaseModel):
    label: str
    count: int


class AnnouncementStatusBreakdown(BaseModel):
    published: int
    draft: int
    expired: int


class DashboardBreakdown(BaseModel):
    lines_by_type: list[LineTypeCount]
    schedules_by_day_type: list[DayTypeCount]
    vehicles_by_status: list[CountByLabel]   # [active, inactive]
    announcements_by_type: list[CountByLabel]
    announcements_by_status: AnnouncementStatusBreakdown
    users_by_role: list[CountByLabel]


# ---------------------------------------------------------------------------
# Operational overview  (tables in React ops panel)
# ---------------------------------------------------------------------------


class ActiveTripItem(BaseModel):
    trip_id: uuid.UUID
    vehicle_id: uuid.UUID
    vehicle_plate: str
    line_id: uuid.UUID
    line_code: str
    line_name: str
    direction: str
    started_at: datetime


class InactiveVehicleItem(BaseModel):
    id: uuid.UUID
    plate: str
    model: str | None
    capacity: int | None


class DraftAnnouncementItem(BaseModel):
    id: uuid.UUID
    title: str
    type: str
    priority: int
    created_at: datetime


class ExpiredAnnouncementItem(BaseModel):
    id: uuid.UUID
    title: str
    type: str
    published_at: datetime | None
    expires_at: datetime | None


class LineWithNoVehicleItem(BaseModel):
    id: uuid.UUID
    code: str
    name: str


class DashboardOperations(BaseModel):
    active_trips: list[ActiveTripItem]
    inactive_vehicles: list[InactiveVehicleItem]
    lines_with_no_active_vehicle: list[LineWithNoVehicleItem]
    draft_announcements: list[DraftAnnouncementItem]
    expired_announcements: list[ExpiredAnnouncementItem]


# ---------------------------------------------------------------------------
# Recent activity  (activity feed in React admin sidebar/table)
# ---------------------------------------------------------------------------


class RecentUserItem(BaseModel):
    id: uuid.UUID
    full_name: str | None
    role: str
    is_active: bool
    created_at: datetime


class RecentLineItem(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    is_active: bool
    updated_at: datetime


class RecentAnnouncementItem(BaseModel):
    id: uuid.UUID
    title: str
    type: str
    is_published: bool
    created_at: datetime


class RecentTripItem(BaseModel):
    trip_id: uuid.UUID
    vehicle_plate: str
    line_code: str
    direction: str
    status: str
    started_at: datetime


class DashboardRecentActivity(BaseModel):
    users: list[RecentUserItem]
    lines: list[RecentLineItem]
    announcements: list[RecentAnnouncementItem]
    trips: list[RecentTripItem]
