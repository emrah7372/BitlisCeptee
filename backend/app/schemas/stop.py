from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class StopScope(str, Enum):
    """
    Coverage scope of a stop.

    - `city`      — urban / in-city route stop (default for existing rows)
    - `intercity` — inter-city terminal or stop
    """

    city = "city"
    intercity = "intercity"


class VehicleType(str, Enum):
    """Primary vehicle type that serves this stop."""

    bus = "bus"
    minibus = "minibus"
    dolmus = "dolmus"


class StopCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    code: str | None = Field(
        default=None,
        max_length=20,
        description="Optional short code, must be unique",
    )
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    is_terminal: bool = Field(
        default=False,
        description="True for major terminals / transfer points",
    )
    scope: StopScope = Field(
        default=StopScope.city,
        description="city = urban stop, intercity = inter-city stop",
    )
    vehicle_type: VehicleType | None = Field(
        default=None,
        description="Primary vehicle type: bus, minibus, dolmus",
    )


class StopUpdate(BaseModel):
    """All fields optional — only provided fields are updated."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(default=None, max_length=20)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_terminal: bool | None = None
    scope: StopScope | None = None
    vehicle_type: VehicleType | None = None


class StopResponse(BaseModel):
    id: uuid.UUID
    name: str
    code: str | None
    latitude: float
    longitude: float
    is_terminal: bool
    is_active: bool
    scope: StopScope
    vehicle_type: VehicleType | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
