from __future__ import annotations

import uuid

from pydantic import BaseModel, Field, model_validator


class StopBrief(BaseModel):
    id: uuid.UUID
    name: str
    latitude: float
    longitude: float

    model_config = {"from_attributes": True}


class LineBrief(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    color_hex: str | None

    model_config = {"from_attributes": True}


class RouteStep(BaseModel):
    line: LineBrief
    from_stop: StopBrief
    to_stop: StopBrief
    intermediate_stop_count: int
    estimated_duration_sec: int | None


class TransferInfo(BaseModel):
    at_stop: StopBrief
    estimated_wait_min: int


class RouteOption(BaseModel):
    route_type: str  # "direct" | "transfer"
    steps: list[RouteStep]
    estimated_total_min: int
    transfer_info: TransferInfo | None = None


class RoutePlanRequest(BaseModel):
    origin_stop_id: uuid.UUID | None = Field(default=None, description="UUID of the origin stop")
    origin_lat: float | None = Field(default=None, ge=-90, le=90, description="Origin latitude")
    origin_lng: float | None = Field(default=None, ge=-180, le=180, description="Origin longitude")
    destination_stop_id: uuid.UUID | None = Field(default=None, description="UUID of the destination stop")
    destination_lat: float | None = Field(default=None, ge=-90, le=90, description="Destination latitude")
    destination_lng: float | None = Field(default=None, ge=-180, le=180, description="Destination longitude")

    @model_validator(mode="after")
    def check_origin_and_destination(self) -> "RoutePlanRequest":
        has_origin = self.origin_stop_id is not None or (
            self.origin_lat is not None and self.origin_lng is not None
        )
        has_dest = self.destination_stop_id is not None or (
            self.destination_lat is not None and self.destination_lng is not None
        )
        if not has_origin:
            raise ValueError(
                "Provide origin_stop_id or both origin_lat and origin_lng."
            )
        if not has_dest:
            raise ValueError(
                "Provide destination_stop_id or both destination_lat and destination_lng."
            )
        return self


class RoutePlanResponse(BaseModel):
    origin: StopBrief
    destination: StopBrief
    options: list[RouteOption]
