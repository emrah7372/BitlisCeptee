from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Line Type
# ---------------------------------------------------------------------------


class LineTypeResponse(BaseModel):
    id: int
    code: str
    label: str

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Line — requests
# ---------------------------------------------------------------------------


class LineCreate(BaseModel):
    code: str = Field(min_length=1, max_length=20, description="Short operator code, e.g. '1' or 'TATVAN'")
    name: str = Field(min_length=1, max_length=100)
    line_type_code: str = Field(description="'city' or 'inter_district'")
    origin_label: str = Field(min_length=1, max_length=100, description="Display name of departure terminal")
    destination_label: str = Field(min_length=1, max_length=100, description="Display name of arrival terminal")
    color_hex: str | None = Field(default=None, max_length=7, description="UI color, e.g. '#E63946'")
    route_geojson: dict[str, Any] | None = Field(default=None, description="GeoJSON LineString for map display")
    operator_notes: str | None = Field(default=None, description="Internal admin notes, not shown in mobile app")


class LineUpdate(BaseModel):
    """All fields optional — only provided fields are updated (PATCH semantics)."""
    code: str | None = Field(default=None, min_length=1, max_length=20)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    line_type_code: str | None = None
    origin_label: str | None = Field(default=None, min_length=1, max_length=100)
    destination_label: str | None = Field(default=None, min_length=1, max_length=100)
    color_hex: str | None = None
    route_geojson: dict[str, Any] | None = None
    operator_notes: str | None = None


# ---------------------------------------------------------------------------
# Line — responses
# ---------------------------------------------------------------------------


class LineResponse(BaseModel):
    """Compact line representation for list views."""
    id: uuid.UUID
    code: str
    name: str
    line_type: LineTypeResponse | None
    origin_label: str
    destination_label: str
    color_hex: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LineStopItemResponse(BaseModel):
    """A stop as it appears within a line's ordered route."""
    line_stop_id: uuid.UUID
    sequence_order: int
    # 'forward' (origin → destination) or 'backward' (return leg). Defaults
    # to 'forward' to match the historical single-direction read paths so
    # existing mobile clients keep working without any change.
    direction: str = "forward"
    stop_id: uuid.UUID
    name: str
    code: str | None
    latitude: float
    longitude: float
    is_terminal: bool
    distance_from_origin_m: int | None
    estimated_duration_sec: int | None


class LineDetailResponse(LineResponse):
    """Full line detail including ordered stops and geojson. Used by both mobile and admin."""
    route_geojson: dict[str, Any] | None
    operator_notes: str | None
    stops: list[LineStopItemResponse] = []


# ---------------------------------------------------------------------------
# Line-Stop management — requests
# ---------------------------------------------------------------------------


class LineStopAddRequest(BaseModel):
    """Add a single stop to a line at an explicit position."""
    stop_id: uuid.UUID
    sequence_order: int = Field(ge=1, description="1-based position in the route")
    # Default 'forward' keeps every legacy POST that didn't know about
    # direction inserting into the outbound leg.
    direction: str = Field(
        default="forward",
        pattern="^(forward|backward)$",
        description="Route leg: 'forward' (outbound) or 'backward' (return)",
    )
    distance_from_origin_m: int | None = Field(default=None, ge=0)
    estimated_duration_sec: int | None = Field(default=None, ge=0)


class LineStopBulkItem(BaseModel):
    """One entry in a bulk stop reorder request. sequence_order is assigned automatically."""
    stop_id: uuid.UUID
    distance_from_origin_m: int | None = Field(default=None, ge=0)
    estimated_duration_sec: int | None = Field(default=None, ge=0)


class LineStopBulkSetRequest(BaseModel):
    """
    Completely replace the stop sequence for a line on a given leg.
    Items are ordered as given — sequence_order is assigned 1..N.
    Send an empty list to clear all stops on that leg.
    """
    stops: list[LineStopBulkItem]
    direction: str = Field(
        default="forward",
        pattern="^(forward|backward)$",
        description="Which leg's sequence to replace",
    )
