from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.enums import Direction, TripStatus


# ---------------------------------------------------------------------------
# Vehicle — requests
# ---------------------------------------------------------------------------


# Curated value sets — keep schema honest at the API edge. The DB enforces
# the same lists via CHECK constraints, but rejecting bad input here gives
# a friendlier error before it ever touches Postgres.
VehicleType = Literal["bus", "minibus", "dolmus"]
VehicleStatus = Literal["active", "idle", "maintenance"]
LocationSource = Literal["phone", "simulator", "real_gps"]


class VehicleCreate(BaseModel):
    code: str | None = Field(
        default=None,
        max_length=20,
        description="Short admin-visible identifier, e.g. 'BUS-01'. Unique when set.",
    )
    plate: str = Field(min_length=1, max_length=15, description="Unique plate number, e.g. '34 ABC 123'")
    model: str | None = Field(default=None, max_length=60, description="Vehicle model, e.g. 'Mercedes Sprinter'")
    capacity: int | None = Field(default=None, ge=1, le=300, description="Passenger capacity")
    tracker_id: str | None = Field(default=None, max_length=60, description="GPS tracker device ID (unique)")
    vehicle_type: VehicleType = Field(
        default="bus",
        description="Vehicle class — bus / minibus / dolmus.",
    )
    status: VehicleStatus = Field(
        default="idle",
        description="Operational state. 'active' = on a trip, 'idle' = ready, 'maintenance' = parked.",
    )
    location_source: LocationSource | None = Field(
        default=None,
        description="GPS feed source. Null until configured.",
    )
    line_id: uuid.UUID | None = Field(
        default=None,
        description=(
            "Optional line to assign the vehicle to on creation. Opens a new "
            "VehicleAssignment row; pass null to leave the vehicle unassigned."
        ),
    )


class VehicleUpdate(BaseModel):
    """All fields optional — PATCH semantics. Pass null to explicitly clear nullable fields."""
    code: str | None = Field(default=None, max_length=20)
    plate: str | None = Field(default=None, min_length=1, max_length=15)
    model: str | None = Field(default=None, max_length=60)
    capacity: int | None = Field(default=None, ge=1, le=300)
    tracker_id: str | None = None
    vehicle_type: VehicleType | None = None
    status: VehicleStatus | None = None
    location_source: LocationSource | None = None
    # line_id has three distinct states the operator might mean:
    #   - field missing → "leave assignment as-is"
    #   - line_id=<uuid> → "reassign to this line"
    #   - line_id=null  → "unassign from any current line"
    # Pydantic can't distinguish "missing" from "null" so callers should use
    # `exclude_unset=True` when dumping; we rely on that in the service.
    line_id: uuid.UUID | None = Field(default=None)


# ---------------------------------------------------------------------------
# Vehicle — responses
# ---------------------------------------------------------------------------


class VehicleLineRef(BaseModel):
    """
    Minimal line reference embedded in VehicleResponse. We ship only the
    fields the admin list/detail views actually render, to keep payloads
    small and avoid a recursive Line→Vehicle expansion.
    """

    id: uuid.UUID
    code: str
    name: str


class VehicleResponse(BaseModel):
    id: uuid.UUID
    code: str | None
    plate: str
    model: str | None
    capacity: int | None
    tracker_id: str | None
    vehicle_type: str
    status: str
    location_source: str | None
    is_active: bool
    current_line: VehicleLineRef | None = Field(
        default=None,
        description="Active line assignment (unassigned_at IS NULL), or null if unassigned",
    )
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Trip — requests
# ---------------------------------------------------------------------------


class TripStartRequest(BaseModel):
    line_id: uuid.UUID
    direction: Direction
    schedule_time_id: uuid.UUID | None = Field(
        default=None,
        description="Optional — bind this trip to a specific schedule departure time",
    )


# ---------------------------------------------------------------------------
# Trip — responses
# ---------------------------------------------------------------------------


class TripResponse(BaseModel):
    id: uuid.UUID
    vehicle_id: uuid.UUID
    line_id: uuid.UUID
    schedule_time_id: uuid.UUID | None
    direction: Direction
    status: TripStatus
    started_at: datetime
    ended_at: datetime | None

    model_config = {"from_attributes": True}


class TripWithVehicleResponse(TripResponse):
    """Admin-enriched trip view that also carries plate for operational dashboards."""
    plate: str


# ---------------------------------------------------------------------------
# Location update — request
# ---------------------------------------------------------------------------


class LocationUpdateRequest(BaseModel):
    latitude: float = Field(ge=-90.0, le=90.0, description="WGS-84 latitude")
    longitude: float = Field(ge=-180.0, le=180.0, description="WGS-84 longitude")
    speed_kmh: int | None = Field(default=None, ge=0, le=300, description="Current speed in km/h")
    heading: int | None = Field(default=None, ge=0, le=359, description="Compass heading 0-359°")
    trip_id: uuid.UUID | None = Field(
        default=None,
        description="Active trip ID if known; server will resolve from DB if omitted",
    )


# ---------------------------------------------------------------------------
# Location — responses
# ---------------------------------------------------------------------------


class LatestLocationResponse(BaseModel):
    """Latest known position pulled from Redis."""
    vehicle_id: uuid.UUID
    plate: str
    latitude: float
    longitude: float
    speed_kmh: int | None
    heading: int | None
    updated_at: str          # ISO-8601 string as stored in Redis
    trip_id: uuid.UUID | None
    line_id: uuid.UUID | None
    direction: str | None


class LiveVehicleItem(BaseModel):
    """Single vehicle entry in a line's live tracking response."""
    vehicle_id: uuid.UUID
    plate: str
    line_id: uuid.UUID
    direction: str
    latitude: float
    longitude: float
    speed_kmh: int | None
    heading: int | None
    updated_at: str


class LineActiveVehiclesResponse(BaseModel):
    """Public live-tracking payload for Flutter route detail screen."""
    line_id: uuid.UUID
    count: int
    vehicles: list[LiveVehicleItem]
