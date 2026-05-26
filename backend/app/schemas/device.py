from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Curated value sets — keep schema honest at the API edge.
# ---------------------------------------------------------------------------

DeviceType = Literal["phone", "tracker", "simulator"]


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


class DeviceCreate(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=80,
        description="Operator-readable label, e.g. 'Driver phone — BUS-01'",
    )
    device_type: DeviceType = Field(
        default="phone",
        description="Source class — phone / tracker / simulator.",
    )
    vehicle_id: uuid.UUID | None = Field(
        default=None,
        description="Optional — pair the device with this vehicle on creation.",
    )


class DeviceUpdate(BaseModel):
    """All fields optional — PATCH semantics."""
    name: str | None = Field(default=None, min_length=1, max_length=80)
    device_type: DeviceType | None = None
    # Three states the operator might mean:
    #   - field missing → "leave pairing as-is"
    #   - vehicle_id=<uuid> → "re-pair with this vehicle"
    #   - vehicle_id=null  → "unpair"
    vehicle_id: uuid.UUID | None = Field(default=None)
    is_active: bool | None = None


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------


class DeviceVehicleRef(BaseModel):
    """Minimal vehicle reference embedded in DeviceResponse."""
    id: uuid.UUID
    code: str | None
    plate: str


class DeviceResponse(BaseModel):
    id: uuid.UUID
    name: str
    device_type: str
    token_prefix: str
    is_active: bool
    last_seen_at: datetime | None
    last_latitude: float | None
    last_longitude: float | None
    last_trip_id: uuid.UUID | None
    vehicle: DeviceVehicleRef | None = Field(
        default=None,
        description="Currently paired vehicle, or null if unpaired.",
    )
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DeviceCreatedResponse(DeviceResponse):
    """
    Returned once at create / rotate time. The raw token is shown a single
    time — the admin must copy it out of the modal before closing. We never
    expose it again.
    """
    token: str = Field(
        description="Raw bearer token. Show once, never persist on the client.",
    )


class DeviceTokenRotateResponse(BaseModel):
    """Lighter payload for the rotate endpoint — only the new token + prefix."""
    id: uuid.UUID
    token: str
    token_prefix: str


# ---------------------------------------------------------------------------
# Device-side requests / responses (driver app, GPS tracker firmware)
# ---------------------------------------------------------------------------


class DeviceHeartbeatRequest(BaseModel):
    """
    Single GPS sample pushed by the driver app or hardware tracker. We do
    not accept vehicle_id / trip_id here — both are resolved server-side
    from the device's pairing and the active trip on that vehicle.
    """
    latitude: float = Field(ge=-90.0, le=90.0, description="WGS-84 latitude")
    longitude: float = Field(ge=-180.0, le=180.0, description="WGS-84 longitude")
    speed_kmh: int | None = Field(default=None, ge=0, le=300, description="Current speed in km/h")
    heading: int | None = Field(default=None, ge=0, le=359, description="Compass heading 0-359°")


class DeviceHeartbeatResponse(BaseModel):
    """
    Acknowledgement payload — small enough to fit a single TCP segment so
    the device can confirm-and-disconnect on every push.
    """
    accepted: bool = True
    vehicle_id: uuid.UUID | None
    trip_id: uuid.UUID | None
    line_id: uuid.UUID | None
    direction: str | None
    server_time: datetime


class DeviceLineRef(BaseModel):
    """Minimal line reference embedded in DeviceMeResponse."""
    id: uuid.UUID
    code: str
    name: str


class DeviceMeResponse(BaseModel):
    """
    Lightweight self-introspection endpoint for the device's connection
    check screen. The driver app calls this once on startup to verify the
    token is configured correctly and to learn which vehicle it is paired
    with.
    """
    id: uuid.UUID
    name: str
    device_type: str
    is_active: bool
    vehicle: DeviceVehicleRef | None
    current_line: DeviceLineRef | None
    last_seen_at: datetime | None
    server_time: datetime
